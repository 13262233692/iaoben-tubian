import re
import logging
from typing import Tuple, List, Optional


logger = logging.getLogger(__name__)


DANGEROUS_COMMANDS = {
    "rm", "rmdir", "unlink", "shred",
    "format", "mkfs", "dd", "fdisk", "parted",
    "chmod", "chown", "chgrp",
    ":(){:|:&};:", "fork bomb",
    "mv /dev/null", "cat /dev/zero", "cat /dev/random",
    "> /dev/sda", "> /dev/hda", "dd if=/dev/zero",
    "wget http", "curl http", "nc -e", "nc -c",
    "reboot", "shutdown", "halt", "poweroff", "init 0", "init 6",
    "systemctl stop", "systemctl disable", "service stop",
    "pkill", "killall", "kill -9",
    "iptables -F", "iptables -X", "ufw disable",
    "passwd", "useradd", "userdel", "usermod",
    "sudo", "su root", "su -",
    "echo c > /proc/sysrq-trigger",
    "echo 1 > /proc/sys/kernel/panic",
    "/proc/sys/vm/drop_caches",
    "rm -rf", "rm -fr", "rm -r", "rm -f",
    "rm -rf /", "rm -rf ~", "rm -rf *",
    "rm -rf /*", "rm -rf ~/*",
    "mv /*", "cp /dev/null",
    "crontab -r", "crontab -d",
    "history -c", "history -w",
    "export PATH=/dev/null", "unset PATH",
    "chmod 000", "chmod -R 777",
    "dd if=/dev/zero of=",
    "mkfs.ext4", "mkfs.xfs", "mkfs.btrfs",
    "true | dd", "yes | dd",
    ":(){:|:&};:",
    "python -c 'import os; os.fork()'",
    "perl -e 'fork'",
    "bash -c 'fork'",
    "forkbomb",
    "wget -O-", "curl | bash", "wget | sh",
    "curl -s http", "wget -q http",
    "nc -l -p", "nc -lvp", "netcat -e",
    "bash -i >& /dev/tcp/",
    "/bin/bash -i > /dev/tcp/",
    "exec /bin/bash",
    "python -c 'import socket,subprocess,os'",
    "perl -MIO -e '$p=fork'",
    "php -r '$sock=fsockopen'",
    "ruby -rsocket -e 'f=TCPSocket.open'",
    "telnet -e",
    "ncat -e", "socat exec:'bash -li'",
    "/etc/shadow", "/etc/passwd",
    "cat /etc/shadow", "cat /etc/passwd",
    "chmod u+s", "chmod +s",
    "setuid", "setgid",
    "echo 0 > /proc/sysrq-trigger",
    "echo b > /proc/sysrq-trigger",
    "echo o > /proc/sysrq-trigger",
    "echo s > /proc/sysrq-trigger",
    "echo u > /proc/sysrq-trigger",
}


DANGEROUS_PATTERNS = [
    r"rm\s+-[rfR]{1,2}",
    r"rm\s+--?recursive",
    r"rm\s+--?force",
    r"dd\s+if=/dev/(zero|random|urandom)",
    r"dd\s+of=/dev/(sd|hd|vd|nvme)",
    r"mkfs\s",
    r"shutdown\s",
    r"reboot\s",
    r"halt\s",
    r"poweroff\s",
    r":\(\)\s*{\s*:\s*\|\s*:\s*&\s*}\s*;",
    r"fork\s*\(\s*\)\s*.*fork",
    r"curl\s+.*\|\s*(bash|sh|zsh)",
    r"wget\s+.*\|\s*(bash|sh|zsh)",
    r"nc\s+.*-[ec]\s+",
    r"netcat\s+.*-[ec]\s+",
    r"/dev/tcp/",
    r"/dev/udp/",
    r">?\s*/dev/(sd|hd|vd|nvme)[a-z]?\d*",
    r"chmod\s+-R\s+777",
    r"chmod\s+000",
    r"chown\s+-R\s+",
    r"pkill\s+-9",
    r"killall\s+-9",
    r"iptables\s+-[FX]",
    r"ufw\s+disable",
    r"crontab\s+-[rd]",
    r"history\s+-[cw]",
    r"unset\s+PATH",
    r"export\s+PATH=/dev/null",
    r"sudo\s+rm",
    r"su\s+.*rm",
]


DANGEROUS_CHARACTERS = ["`", "eval", "exec"]


SAFE_COMMAND_WHITELIST = {
    "echo", "cat", "grep", "awk", "sed", "cut", "sort", "uniq", "wc",
    "netstat", "ss", "lsof", "nmap", "nc",
    "ps", "top", "htop", "df", "du", "free", "vmstat", "iostat",
    "find", "ls", "pwd", "cd", "mkdir", "cp", "mv", "head", "tail",
    "tee", "xargs", "tr", "paste", "join", "test", "[", "]",
    "ifconfig", "ip", "ping", "traceroute", "dig", "nslookup",
    "printf", "print", "read", "select", "basename", "dirname",
    "sort", "uniq", "wc", "head", "tail", "nl", "pr", "fold", "fmt",
    "expand", "unexpand", "column", "rs", "paste", "join",
    "grep", "egrep", "fgrep", "sed", "awk", "cut", "paste",
    "true", "false", "yes", "no", "sleep", "wait",
    "hostname", "whoami", "date", "uname", "uptime", "tty",
}


class SecurityViolation(Exception):
    def __init__(self, message: str, pattern: str = None):
        super().__init__(message)
        self.pattern = pattern
        self.message = message


class SecurityScanner:
    def __init__(self, enable_strict: bool = True):
        self.enable_strict = enable_strict
        self.dangerous_patterns_compiled = [re.compile(p, re.IGNORECASE) for p in DANGEROUS_PATTERNS]

    def scan_script(self, script: str) -> Tuple[bool, Optional[str]]:
        lines = script.split('\n')
        for line_num, line in enumerate(lines, 1):
            is_safe, reason = self.scan_line(line.strip())
            if not is_safe:
                logger.warning(f"Security violation detected at line {line_num}: {reason}")
                return False, f"Line {line_num}: {reason}"
        return True, None

    def scan_line(self, line: str) -> Tuple[bool, Optional[str]]:
        if not line or line.startswith('#'):
            return True, None

        for cmd in DANGEROUS_COMMANDS:
            pattern = r'(?<![\w-])' + re.escape(cmd) + r'(?![\w-])'
            if re.search(pattern, line, re.IGNORECASE):
                return False, f"Dangerous command detected: {cmd}"

        for pattern in self.dangerous_patterns_compiled:
            if pattern.search(line):
                return False, f"Dangerous pattern matched: {pattern.pattern}"

        for char in DANGEROUS_CHARACTERS:
            if char in line:
                return False, f"Dangerous character/construct detected: {char}"

        return True, None

    def sanitize_script(self, script: str) -> str:
        lines = script.split('\n')
        safe_lines = []
        for line in lines:
            if self._is_line_safe(line):
                safe_lines.append(line)
            else:
                safe_lines.append(f"# SECURITY: Removed potentially dangerous line")
                logger.warning(f"Removed dangerous line: {line[:100]}...")
        return '\n'.join(safe_lines)

    def _is_line_safe(self, line: str) -> bool:
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            return True

        for cmd in DANGEROUS_COMMANDS:
            pattern = r'(?<![\w-])' + re.escape(cmd) + r'(?![\w-])'
            if re.search(pattern, stripped, re.IGNORECASE):
                return False

        for pattern in self.dangerous_patterns_compiled:
            if pattern.search(stripped):
                return False

        for char in DANGEROUS_CHARACTERS:
            if char in stripped:
                return False

        return True

    def validate_genes(self, genes: List[str]) -> Tuple[bool, Optional[str]]:
        combined = ' '.join(genes)
        return self.scan_line(combined)

    def check_command_safety(self, command: str) -> bool:
        is_safe, _ = self.scan_line(command)
        return is_safe


DEFAULT_SCANNER = SecurityScanner(enable_strict=True)


def secure_script(script: str) -> str:
    return DEFAULT_SCANNER.sanitize_script(script)


def is_script_safe(script: str) -> Tuple[bool, Optional[str]]:
    return DEFAULT_SCANNER.scan_script(script)


def is_gene_safe(gene: str) -> bool:
    return DEFAULT_SCANNER.check_command_safety(gene)
