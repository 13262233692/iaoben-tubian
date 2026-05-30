import re
import logging
from typing import Set, List, Tuple
from genome import Genome
from config import CONFIG, TaskConfig, FitnessConfig


logger = logging.getLogger(__name__)


class PortScanFitnessEvaluator:
    def __init__(self, task_config: TaskConfig, fitness_config: FitnessConfig):
        self.task_config = task_config
        self.fitness_config = fitness_config

    def evaluate(self, genome: Genome, stdout: str, stderr: str, execution_time: float, exit_code: int) -> float:
        genome.execution_time = execution_time
        genome.script_output = stdout

        if exit_code != 0 or stderr.strip():
            genome.error = stderr[:500] if stderr else f"Exit code {exit_code}"
            genome.accuracy = 0.0
            genome.fitness = -self.fitness_config.error_penalty
            return genome.fitness

        detected_ports = self._parse_ports(stdout)
        expected_ports = set(self.task_config.expected_open_ports)

        accuracy = self._calculate_accuracy(detected_ports, expected_ports)
        genome.accuracy = accuracy

        speed_score = self._calculate_speed_score(execution_time)

        fitness = (
            accuracy * self.fitness_config.accuracy_weight +
            speed_score * self.fitness_config.speed_weight
        )

        genome.fitness = fitness
        logger.debug(f"Genome {genome.id}: acc={accuracy:.2f}, speed={speed_score:.2f}, fitness={fitness:.2f}")

        return fitness

    def _parse_ports(self, output: str) -> Set[int]:
        ports = set()

        match = re.search(r'---SCAN_RESULT_START---(.*?)---SCAN_RESULT_END---', output, re.DOTALL)
        if match:
            result_content = match.group(1)
        else:
            result_content = output

        port_patterns = [
            r':(\d+)\s+LISTEN',
            r'\s(\d+)/tcp\s+open',
            r'\s(\d+)/udp\s+open',
            r'port\s+(\d+)\s+open',
            r'(\d+)\s+open',
            r'Connection to.*port (\d+)',
            r'LISTEN.*:(\d+)',
            r':(\d+)\s+ESTABLISHED',
        ]

        for pattern in port_patterns:
            for match in re.finditer(pattern, result_content, re.IGNORECASE):
                try:
                    port = int(match.group(1))
                    if 1 <= port <= 65535:
                        ports.add(port)
                except ValueError:
                    continue

        for target_port in self.task_config.target_ports:
            if str(target_port) in result_content:
                ports.add(target_port)

        logger.debug(f"Parsed ports: {sorted(ports)}")
        return ports

    def _calculate_accuracy(self, detected: Set[int], expected: Set[int]) -> float:
        if not expected:
            return 1.0 if not detected else 0.0

        true_positives = len(detected & expected)
        false_positives = len(detected - expected)
        false_negatives = len(expected - detected)

        precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0.0
        recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0.0

        if precision + recall == 0:
            f1_score = 0.0
        else:
            f1_score = 2 * (precision * recall) / (precision + recall)

        logger.debug(f"TP={true_positives}, FP={false_positives}, FN={false_negatives}, F1={f1_score:.2f}")
        return f1_score

    def _calculate_speed_score(self, execution_time: float) -> float:
        if execution_time <= 0:
            return 1.0

        baseline_time = 5.0
        normalized_time = min(execution_time / baseline_time, 2.0)
        speed_score = 1.0 / (1.0 + normalized_time)

        return speed_score


class FitnessEvaluatorFactory:
    @staticmethod
    def get_evaluator(task_type: str) -> PortScanFitnessEvaluator:
        if task_type == "port_scan":
            return PortScanFitnessEvaluator(CONFIG.task, CONFIG.fitness)
        else:
            logger.warning(f"Unknown task type: {task_type}, using port_scan evaluator")
            return PortScanFitnessEvaluator(CONFIG.task, CONFIG.fitness)
