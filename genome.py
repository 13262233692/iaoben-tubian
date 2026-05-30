import random
import hashlib
import logging
from dataclasses import dataclass, field
from typing import List, Optional
from config import CONFIG
from security import DEFAULT_SCANNER, is_gene_safe


logger = logging.getLogger(__name__)


SAFE_SHELL_BUILDING_BLOCKS = [
    "echo", "cat", "grep", "awk", "sed", "cut", "sort", "uniq", "wc",
    "netstat", "ss", "lsof", "nmap", "nc",
    "ps", "top", "htop", "df", "du", "free", "vmstat", "iostat",
    "find", "ls", "pwd", "cd", "mkdir", "cp",
    "tar", "gzip", "unzip",
    "ifconfig", "ip", "ping", "traceroute", "dig", "nslookup",
    "head", "tail", "tee", "xargs", "tr", "paste", "join",
    "test", "[", "]", "&&", "||", ";", "|", ">", ">>", "<",
    "$1", "$2", "$@", "$?", "$!", "$$", "$0",
    "for", "while", "do", "done", "if", "then", "else", "fi", "case", "esac",
    "function", "return", "exit", "break", "continue",
    "local", "export", "readonly",
    "printf", "print", "read", "select",
    "2>&1", "/dev/null", "/tmp", "/var/log",
    "grep -v", "grep -E", "awk '{print'", "sort -n", "uniq -c",
    "netstat -tuln", "ss -tuln", "lsof -i", "nc -zv", "nmap -p",
    "ps aux", "ps -ef", "top -bn1", "df -h", "du -sh",
    "find . -type f", "find . -name", "ls -la", "ls -lht",
    "ping -c 1", "ping -W 1",
    "tail -f", "tail -n 100", "head -n 20",
    "grep -E '([0-9]{1,3}\\.){3}[0-9]{1,3}'",
    "grep -E '[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+'",
    "awk '{sum+=$1} END {print sum}'",
    "awk '{if($1>max) max=$1} END {print max}'",
    "sort | uniq -c | sort -rn",
    "tr ' ' '\\n'", "tr 'A-Z' 'a-z'",
    "22", "80", "443", "3306", "6379", "8080", "8443",
    "LISTEN", "ESTABLISHED", "TIME_WAIT", "CLOSE_WAIT",
    "tcp", "udp", "icmp", "http", "https",
    "root", "admin", "user", "daemon",
    "localhost", "127.0.0.1", "0.0.0.0",
    "CONNECTED", "OPEN", "CLOSED", "FILTERED",
    "-p", "-n", "-v", "-q", "-s", "-r", "-t", "-u", "-l", "-a",
    "| grep", "| awk", "| sort", "| uniq", "| wc -l",
    "> /tmp/scan_result.txt", ">> /tmp/scan_result.txt",
    "hostname", "whoami", "date", "uname", "uptime",
    "true", "false", "sleep", "wait",
]


SHELL_BUILDING_BLOCKS = SAFE_SHELL_BUILDING_BLOCKS


@dataclass
class Genome:
    genes: List[str] = field(default_factory=list)
    fitness: float = 0.0
    execution_time: float = 0.0
    accuracy: float = 0.0
    script_output: str = ""
    error: Optional[str] = None
    generation: int = 0
    id: str = field(default_factory=lambda: hashlib.md5(str(random.random()).encode()).hexdigest()[:8])

    def __post_init__(self):
        if not self.genes:
            self.genes = self._random_genes()

    def _random_genes(self) -> List[str]:
        length = random.randint(
            CONFIG.evolution.min_script_length,
            CONFIG.evolution.max_script_length
        )
        genes = []
        for _ in range(length):
            genes.append(self._get_safe_gene())
        return genes

    def to_shell_script(self, validate: bool = True) -> str:
        script_parts = ["#!/bin/bash", "set -e", ""]
        script_parts.extend(self._genes_to_commands())
        script_parts.extend([
            "",
            "echo '---SCAN_RESULT_START---'",
            "echo \"$RESULT_OUTPUT\"",
            "echo '---SCAN_RESULT_END---'"
        ])
        raw_script = "\n".join(script_parts)

        if validate:
            is_safe, reason = DEFAULT_SCANNER.scan_script(raw_script)
            if not is_safe:
                logger.warning(f"Script security violation detected: {reason}")
                safe_script = DEFAULT_SCANNER.sanitize_script(raw_script)
                return safe_script

        return raw_script

    def is_safe(self) -> bool:
        script = self.to_shell_script(validate=False)
        is_safe, _ = DEFAULT_SCANNER.scan_script(script)
        return is_safe

    def _genes_to_commands(self) -> List[str]:
        if not self.genes:
            return ["echo 'empty script'"]

        commands = []
        current_cmd = []
        result_var_set = False

        for gene in self.genes:
            if gene in [";", "&&", "||", "|"]:
                if current_cmd:
                    cmd_str = " ".join(current_cmd)
                    if not result_var_set:
                        commands.append(f"RESULT_OUTPUT=$({cmd_str})")
                        result_var_set = True
                    else:
                        commands.append(cmd_str)
                    current_cmd = []
                if gene != ";":
                    current_cmd.append(gene)
            elif gene.startswith(">") or gene.startswith(">>"):
                if current_cmd:
                    commands.append(" ".join(current_cmd + [gene]))
                    current_cmd = []
            elif gene in ["do", "then", "else"]:
                if current_cmd:
                    commands.append(" ".join(current_cmd))
                    current_cmd = []
                commands.append(gene)
            elif gene in ["done", "fi", "esac"]:
                if current_cmd:
                    commands.append(" ".join(current_cmd))
                    current_cmd = []
                commands.append(gene)
            else:
                current_cmd.append(gene)

        if current_cmd:
            cmd_str = " ".join(current_cmd)
            if not result_var_set:
                commands.append(f"RESULT_OUTPUT=$({cmd_str})")
            else:
                commands.append(cmd_str)

        if not result_var_set:
            commands.append("RESULT_OUTPUT='no result'")

        return commands

    def _get_safe_gene(self) -> str:
        for _ in range(100):
            candidate = random.choice(SHELL_BUILDING_BLOCKS)
            if is_gene_safe(candidate):
                return candidate
        return "echo"

    def mutate(self, mutation_rate: float = None) -> None:
        rate = mutation_rate or CONFIG.evolution.mutation_rate
        new_genes = []

        for gene in self.genes:
            if random.random() < rate:
                mutation_type = random.choice(["replace", "delete", "insert"])
                if mutation_type == "replace":
                    new_genes.append(self._get_safe_gene())
                elif mutation_type == "insert":
                    new_genes.append(gene)
                    new_genes.append(self._get_safe_gene())
            else:
                new_genes.append(gene)

        if random.random() < rate * 0.5 and len(new_genes) > CONFIG.evolution.min_script_length:
            del new_genes[random.randint(0, len(new_genes) - 1)]

        max_len = CONFIG.evolution.max_script_length
        if len(new_genes) > max_len:
            new_genes = new_genes[:max_len]

        is_safe, reason = DEFAULT_SCANNER.validate_genes(new_genes)
        if not is_safe:
            logger.warning(f"Mutation produced unsafe genes: {reason}")
            new_genes = [g for g in new_genes if is_gene_safe(g)]

        self.genes = new_genes
        self.id = hashlib.md5(str(self.genes).encode()).hexdigest()[:8]

    def crossover(self, other: 'Genome', crossover_rate: float = None) -> 'Genome':
        rate = crossover_rate or CONFIG.evolution.crossover_rate
        if random.random() > rate:
            return Genome(genes=self._filter_safe_genes(self.genes.copy()))

        min_len = min(len(self.genes), len(other.genes))
        if min_len < 2:
            return Genome(genes=self._filter_safe_genes(self.genes.copy()))

        crossover_point = random.randint(1, min_len - 1)
        child_genes = self.genes[:crossover_point] + other.genes[crossover_point:]

        max_len = CONFIG.evolution.max_script_length
        if len(child_genes) > max_len:
            child_genes = child_genes[:max_len]

        safe_genes = self._filter_safe_genes(child_genes)
        return Genome(genes=safe_genes)

    def _filter_safe_genes(self, genes: List[str]) -> List[str]:
        return [g for g in genes if is_gene_safe(g)]

    def clone(self) -> 'Genome':
        return Genome(
            genes=self.genes.copy(),
            fitness=self.fitness,
            execution_time=self.execution_time,
            accuracy=self.accuracy,
            generation=self.generation
        )

    def __lt__(self, other: 'Genome') -> bool:
        return self.fitness < other.fitness

    def __repr__(self) -> str:
        return f"Genome(id={self.id}, fitness={self.fitness:.2f}, acc={self.accuracy:.2f}, time={self.execution_time:.2f}s)"
