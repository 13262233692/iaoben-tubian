import time
import logging
import paramiko
from typing import Tuple, Optional
from tenacity import retry, stop_after_attempt, wait_exponential
from config import SSHConfig
from security import DEFAULT_SCANNER, SecurityViolation


logger = logging.getLogger(__name__)


class SSHExecutor:
    def __init__(self, config: SSHConfig):
        self.config = config
        self.client = None

    def connect(self) -> None:
        if self.client and self.client.get_transport() and self.client.get_transport().is_active():
            return

        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        connect_kwargs = {
            "hostname": self.config.host,
            "port": self.config.port,
            "username": self.config.username,
            "timeout": self.config.timeout,
        }

        if self.config.key_file:
            connect_kwargs["key_filename"] = self.config.key_file
        elif self.config.password:
            connect_kwargs["password"] = self.config.password

        self.client.connect(**connect_kwargs)
        logger.debug(f"Connected to {self.config.host}:{self.config.port}")

    def disconnect(self) -> None:
        if self.client:
            self.client.close()
            self.client = None
            logger.debug("Disconnected from SSH")

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def execute_script(self, script: str, timeout: int = 60) -> Tuple[str, str, float, int]:
        is_safe, reason = DEFAULT_SCANNER.scan_script(script)
        if not is_safe:
            logger.error(f"Security violation detected in script: {reason}")
            raise SecurityViolation(f"Script rejected due to security policy: {reason}")

        self.connect()

        start_time = time.time()
        remote_script_path = f"/tmp/evo_script_{int(time.time())}_{hash(script) % 10000}.sh"

        try:
            sftp = self.client.open_sftp()
            with sftp.file(remote_script_path, 'w') as f:
                f.write(script)
            sftp.chmod(remote_script_path, 0o755)
            sftp.close()

            stdin, stdout, stderr = self.client.exec_command(
                f"bash {remote_script_path}",
                timeout=timeout
            )

            exit_status = stdout.channel.recv_exit_status()
            stdout_str = stdout.read().decode('utf-8', errors='replace')
            stderr_str = stderr.read().decode('utf-8', errors='replace')

            execution_time = time.time() - start_time

            logger.debug(f"Script executed in {execution_time:.2f}s, exit code: {exit_status}")

            return stdout_str, stderr_str, execution_time, exit_status

        except paramiko.SSHException as e:
            logger.error(f"SSH error: {e}")
            self.disconnect()
            raise
        except Exception as e:
            logger.error(f"Execution error: {e}")
            raise
        finally:
            try:
                self.client.exec_command(f"rm -f {remote_script_path}", timeout=10)
            except:
                pass

    def execute_command(self, command: str, timeout: int = 30) -> Tuple[str, str, float, int]:
        self.connect()

        start_time = time.time()
        stdin, stdout, stderr = self.client.exec_command(command, timeout=timeout)

        exit_status = stdout.channel.recv_exit_status()
        stdout_str = stdout.read().decode('utf-8', errors='replace')
        stderr_str = stderr.read().decode('utf-8', errors='replace')

        execution_time = time.time() - start_time

        return stdout_str, stderr_str, execution_time, exit_status

    def test_connection(self) -> bool:
        try:
            self.connect()
            stdout, _, _, _ = self.execute_command("echo 'connection_test'")
            return "connection_test" in stdout
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False
