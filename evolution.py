import random
import logging
import os
from datetime import datetime
from typing import List, Optional
from genome import Genome
from ssh_executor import SSHExecutor
from fitness import FitnessEvaluatorFactory
from config import CONFIG
from security import SecurityViolation
from database import HistoryDatabase


logger = logging.getLogger(__name__)


class EvolutionEngine:
    def __init__(self, ssh_executor: SSHExecutor, db_config=None):
        self.ssh_executor = ssh_executor
        self.evaluator = FitnessEvaluatorFactory.get_evaluator(CONFIG.task.task_type)
        self.population: List[Genome] = []
        self.generation = 0
        self.best_genome: Optional[Genome] = None
        self.history = []
        self._init_database(db_config)

    def _init_database(self, db_config=None):
        if not CONFIG.database.enabled:
            self.database = None
            logger.info("Database persistence is disabled")
            return

        try:
            if db_config is None:
                db_config = CONFIG.database.to_database_config()
            self.database = HistoryDatabase(db_config)
            self.database.connect()
            logger.info("Database persistence initialized")
        except Exception as e:
            logger.warning(f"Failed to initialize database: {e}")
            self.database = None

    def save_best_to_database(self) -> Optional[int]:
        if not self.database or not self.best_genome:
            return None

        try:
            script_content = self.best_genome.to_shell_script()
            record_id = self.database.insert_script(
                script_content=script_content,
                create_time=datetime.utcnow()
            )
            self._last_db_record_id = record_id
            logger.info(f"Best genome saved to database with id={record_id}")
            return record_id
        except Exception as e:
            logger.error(f"Failed to save best genome to database: {e}")
            return None

    def initialize_population(self) -> None:
        logger.info(f"Initializing population with {CONFIG.evolution.population_size} individuals")
        self.population = [Genome() for _ in range(CONFIG.evolution.population_size)]
        self.generation = 0

    def evaluate_population(self) -> None:
        logger.info(f"Evaluating generation {self.generation}...")

        for i, genome in enumerate(self.population):
            if genome.fitness != 0.0 and genome.generation == self.generation:
                continue

            try:
                if not genome.is_safe():
                    logger.warning(f"Genome {genome.id} failed security check, skipping execution")
                    genome.fitness = -CONFIG.fitness.error_penalty * 2
                    genome.error = "Security violation: dangerous commands detected"
                    genome.generation = self.generation
                    continue

                script = genome.to_shell_script()
                stdout, stderr, exec_time, exit_code = self.ssh_executor.execute_script(
                    script,
                    timeout=CONFIG.ssh.timeout
                )
                fitness = self.evaluator.evaluate(genome, stdout, stderr, exec_time, exit_code)
                genome.generation = self.generation

                logger.debug(
                    f"  [{i+1}/{len(self.population)}] Genome {genome.id}: "
                    f"fitness={fitness:.2f}, acc={genome.accuracy:.2f}, "
                    f"time={exec_time:.2f}s"
                )

            except SecurityViolation as e:
                logger.error(f"Security violation for genome {genome.id}: {e}")
                genome.fitness = -CONFIG.fitness.error_penalty * 2
                genome.error = f"Security violation: {e}"
                genome.generation = self.generation

            except Exception as e:
                logger.error(f"Error evaluating genome {genome.id}: {e}")
                genome.fitness = -CONFIG.fitness.error_penalty
                genome.error = str(e)[:500]
                genome.generation = self.generation

        self.population.sort(reverse=True)

        if not self.best_genome or self.population[0].fitness > self.best_genome.fitness:
            self.best_genome = self.population[0].clone()
            logger.info(f"  New best genome: {self.best_genome.id}, fitness={self.best_genome.fitness:.2f}")

    def select_parent_tournament(self) -> Genome:
        tournament_size = CONFIG.evolution.tournament_size
        tournament = random.sample(self.population, min(tournament_size, len(self.population)))
        tournament.sort(reverse=True)
        return tournament[0]

    def select_parent_roulette(self) -> Genome:
        total_fitness = sum(max(0, g.fitness) for g in self.population)
        if total_fitness <= 0:
            return random.choice(self.population)

        pick = random.uniform(0, total_fitness)
        current = 0
        for genome in self.population:
            current += max(0, genome.fitness)
            if current > pick:
                return genome
        return self.population[0]

    def create_next_generation(self) -> None:
        new_population = []

        elite_size = CONFIG.evolution.elite_size
        elites = self.population[:elite_size]
        for elite in elites:
            new_population.append(elite.clone())
        logger.debug(f"  Elites preserved: {len(elites)}")

        while len(new_population) < CONFIG.evolution.population_size:
            parent1 = self.select_parent_tournament()
            parent2 = self.select_parent_tournament()

            child = parent1.crossover(parent2)
            child.mutate()

            new_population.append(child)

        self.population = new_population
        self.generation += 1

    def evolve(self, max_generations: Optional[int] = None) -> Genome:
        max_gen = max_generations or CONFIG.evolution.max_generations
        self.initialize_population()

        logger.info(f"Starting evolution for {max_gen} generations")
        logger.info(f"Population size: {CONFIG.evolution.population_size}")
        logger.info(f"Mutation rate: {CONFIG.evolution.mutation_rate}")
        logger.info(f"Crossover rate: {CONFIG.evolution.crossover_rate}")

        for gen in range(max_gen):
            self.evaluate_population()

            avg_fitness = sum(g.fitness for g in self.population) / len(self.population)
            avg_accuracy = sum(g.accuracy for g in self.population) / len(self.population)
            avg_time = sum(g.execution_time for g in self.population) / len(self.population)

            self.history.append({
                'generation': self.generation,
                'best_fitness': self.population[0].fitness,
                'avg_fitness': avg_fitness,
                'best_accuracy': self.population[0].accuracy,
                'avg_accuracy': avg_accuracy,
                'best_time': self.population[0].execution_time,
                'avg_time': avg_time,
            })

            logger.info(
                f"Generation {self.generation}: "
                f"Best={self.population[0].fitness:.2f}, "
                f"Avg={avg_fitness:.2f}, "
                f"Best Acc={self.population[0].accuracy:.2f}, "
                f"Best Time={self.population[0].execution_time:.2f}s"
            )

            if self.best_genome and self.best_genome.accuracy >= 0.95:
                logger.info("Target accuracy reached! Stopping evolution.")
                break

            if gen < max_gen - 1:
                self.create_next_generation()

        logger.info(f"Evolution complete. Best genome: {self.best_genome}")

        db_record_id = self.save_best_to_database()
        if db_record_id:
            logger.info(f"Best genome archived to database with record id: {db_record_id}")

        return self.best_genome

    def save_best_script(self, output_dir: str = None) -> str:
        if not self.best_genome:
            raise ValueError("No best genome found")

        output_path = output_dir or CONFIG.output_dir
        os.makedirs(output_path, exist_ok=True)

        script_path = os.path.join(output_path, f"best_script_{self.best_genome.id}.sh")
        with open(script_path, 'w') as f:
            f.write(self.best_genome.to_shell_script())

        info_path = os.path.join(output_path, f"best_script_{self.best_genome.id}_info.txt")
        with open(info_path, 'w') as f:
            f.write(f"Genome ID: {self.best_genome.id}\n")
            f.write(f"Generation: {self.best_genome.generation}\n")
            f.write(f"Fitness: {self.best_genome.fitness:.4f}\n")
            f.write(f"Accuracy: {self.best_genome.accuracy:.4f}\n")
            f.write(f"Execution Time: {self.best_genome.execution_time:.4f}s\n")
            f.write(f"\nGenes:\n")
            f.write("\n".join(self.best_genome.genes))
            f.write(f"\n\nOutput:\n{self.best_genome.script_output}")
            if self.best_genome.error:
                f.write(f"\n\nError:\n{self.best_genome.error}")

        logger.info(f"Best script saved to {script_path}")
        return script_path

    def print_progress(self) -> None:
        if not self.history:
            return

        latest = self.history[-1]
        print("\n" + "="*60)
        print(f"Generation {latest['generation']} Progress")
        print("="*60)
        print(f"  Best Fitness:  {latest['best_fitness']:.4f}")
        print(f"  Avg Fitness:   {latest['avg_fitness']:.4f}")
        print(f"  Best Accuracy: {latest['best_accuracy']:.4f}")
        print(f"  Avg Accuracy:  {latest['avg_accuracy']:.4f}")
        print(f"  Best Time:     {latest['best_time']:.4f}s")
        print(f"  Avg Time:      {latest['avg_time']:.4f}s")
        print("="*60 + "\n")
