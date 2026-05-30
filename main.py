#!/usr/bin/env python3
import logging
import os
import sys
import click
from datetime import datetime
from config import CONFIG
from ssh_executor import SSHExecutor
from evolution import EvolutionEngine
from database import HistoryDatabase


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


@click.group()
@click.option('--host', default=None, help='SSH host')
@click.option('--port', type=int, default=None, help='SSH port')
@click.option('--username', default=None, help='SSH username')
@click.option('--password', default=None, help='SSH password')
@click.option('--key-file', default=None, help='SSH private key file path')
@click.option('--db-type', type=click.Choice(['sqlite', 'mysql']), default=None, help='Database type')
@click.option('--db-host', default=None, help='Database host')
@click.option('--db-port', type=int, default=None, help='Database port')
@click.option('--db-user', default=None, help='Database username')
@click.option('--db-pass', default=None, help='Database password')
@click.option('--db-name', default=None, help='Database name')
@click.option('--no-db', is_flag=True, help='Disable database persistence')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
@click.pass_context
def cli(ctx, host, port, username, password, key_file, db_type, db_host, db_port, db_user, db_pass, db_name, no_db, verbose):
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if host:
        CONFIG.ssh.host = host
    if port:
        CONFIG.ssh.port = port
    if username:
        CONFIG.ssh.username = username
    if password:
        CONFIG.ssh.password = password
    if key_file:
        CONFIG.ssh.key_file = key_file

    if no_db:
        CONFIG.database.enabled = False
    if db_type:
        CONFIG.database.db_type = db_type
    if db_host:
        CONFIG.database.host = db_host
    if db_port:
        CONFIG.database.port = db_port
    if db_user:
        CONFIG.database.username = db_user
    if db_pass:
        CONFIG.database.password = db_pass
    if db_name:
        CONFIG.database.database = db_name

    ctx.ensure_object(dict)
    ctx.obj['config'] = CONFIG


@cli.command()
@click.option('--generations', '-g', type=int, default=None, help='Number of generations')
@click.option('--population', '-p', type=int, default=None, help='Population size')
@click.option('--mutation-rate', type=float, default=None, help='Mutation rate')
@click.option('--crossover-rate', type=float, default=None, help='Crossover rate')
@click.option('--output-dir', '-o', default=None, help='Output directory for best scripts')
@click.pass_context
def evolve(ctx, generations, population, mutation_rate, crossover_rate, output_dir):
    config = ctx.obj['config']

    if generations:
        config.evolution.max_generations = generations
    if population:
        config.evolution.population_size = population
    if mutation_rate:
        config.evolution.mutation_rate = mutation_rate
    if crossover_rate:
        config.evolution.crossover_rate = crossover_rate
    if output_dir:
        config.output_dir = output_dir

    click.echo(click.style("="*60, fg='cyan'))
    click.echo(click.style("  Darwin Shell Script Evolution Agent", fg='cyan', bold=True))
    click.echo(click.style("="*60, fg='cyan'))
    click.echo()

    click.echo(f"SSH Host:     {config.ssh.host}:{config.ssh.port}")
    click.echo(f"SSH Username: {config.ssh.username}")
    click.echo(f"Generations:  {config.evolution.max_generations}")
    click.echo(f"Population:   {config.evolution.population_size}")
    click.echo(f"Mutation:     {config.evolution.mutation_rate}")
    click.echo(f"Crossover:    {config.evolution.crossover_rate}")
    click.echo()

    try:
        with SSHExecutor(config.ssh) as ssh:
            click.echo(click.style("Testing SSH connection...", fg='yellow'))
            if not ssh.test_connection():
                click.echo(click.style("SSH connection failed!", fg='red'))
                sys.exit(1)
            click.echo(click.style("SSH connection successful!", fg='green'))
            click.echo()

            engine = EvolutionEngine(ssh)

            click.echo(click.style("Starting evolution...", fg='yellow'))
            click.echo()

            best_genome = engine.evolve()

            click.echo()
            click.echo(click.style("="*60, fg='green'))
            click.echo(click.style("  Evolution Complete!", fg='green', bold=True))
            click.echo(click.style("="*60, fg='green'))
            click.echo()
            click.echo(f"Best Genome ID:  {best_genome.id}")
            click.echo(f"Fitness Score:   {best_genome.fitness:.4f}")
            click.echo(f"Accuracy:        {best_genome.accuracy:.4f}")
            click.echo(f"Execution Time:  {best_genome.execution_time:.4f}s")
            click.echo(f"Generation:      {best_genome.generation}")
            click.echo()

            script_path = engine.save_best_script(output_dir)
            click.echo(click.style(f"Best script saved to: {script_path}", fg='green'))

            if engine.database and engine.best_genome:
                db_record_id = getattr(engine, '_last_db_record_id', None)
                if db_record_id:
                    click.echo(click.style(f"Archived to database (unicorn_pro_history) with id: {db_record_id}", fg='green'))

    except Exception as e:
        click.echo(click.style(f"Error: {e}", fg='red'))
        logger.exception("Evolution failed")
        sys.exit(1)


@cli.command()
@click.pass_context
def test_connection(ctx):
    config = ctx.obj['config']

    click.echo(f"Testing connection to {config.ssh.host}:{config.ssh.port}...")

    try:
        with SSHExecutor(config.ssh) as ssh:
            if ssh.test_connection():
                click.echo(click.style("Connection successful!", fg='green'))
            else:
                click.echo(click.style("Connection failed!", fg='red'))
    except Exception as e:
        click.echo(click.style(f"Connection error: {e}", fg='red'))


@cli.command()
@click.option('--script', '-s', required=True, help='Shell script file to execute')
@click.pass_context
def run_script(ctx, script):
    config = ctx.obj['config']

    with open(script, 'r') as f:
        script_content = f.read()

    try:
        with SSHExecutor(config.ssh) as ssh:
            click.echo(f"Executing script on {config.ssh.host}...")
            stdout, stderr, exec_time, exit_code = ssh.execute_script(script_content)

            click.echo(f"\nExit Code: {exit_code}")
            click.echo(f"Execution Time: {exec_time:.2f}s")
            click.echo("\nSTDOUT:")
            click.echo(stdout)
            if stderr:
                click.echo("\nSTDERR:")
                click.echo(click.style(stderr, fg='yellow'))

    except Exception as e:
        click.echo(click.style(f"Error: {e}", fg='red'))


@cli.command()
@click.option('--expected-ports', '-e', default='22,80', help='Expected open ports (comma-separated)')
@click.option('--target-ports', '-t', default='22,80,443,3306,6379', help='Target ports to scan (comma-separated)')
@click.pass_context
def configure(ctx, expected_ports, target_ports):
    config = ctx.obj['config']

    config.task.expected_open_ports = [int(p.strip()) for p in expected_ports.split(',')]
    config.task.target_ports = [int(p.strip()) for p in target_ports.split(',')]

    click.echo("Task Configuration:")
    click.echo(f"  Expected Open Ports: {config.task.expected_open_ports}")
    click.echo(f"  Target Ports:        {config.task.target_ports}")


@cli.command()
def info():
    click.echo(click.style("="*60, fg='cyan'))
    click.echo(click.style("  Darwin Shell Script Evolution Agent", fg='cyan', bold=True))
    click.echo(click.style("="*60, fg='cyan'))
    click.echo()
    click.echo("A genetic algorithm-based tool that evolves Shell scripts for")
    click.echo("system automation tasks (like port scanning) using SSH.")
    click.echo()
    click.echo("Key Features:")
    click.echo("  - Natural selection algorithm for script evolution")
    click.echo("  - SSH execution on remote target machines")
    click.echo("  - Fitness based on execution speed and accuracy")
    click.echo("  - Tournament selection, crossover, and mutation")
    click.echo("  - Database persistence (unicorn_pro_history table)")
    click.echo()
    click.echo("Commands:")
    click.echo("  evolve           Run the evolution process")
    click.echo("  test-connection  Test SSH connectivity")
    click.echo("  run-script       Execute a script file via SSH")
    click.echo("  configure        Configure task parameters")
    click.echo("  info             Show this information")
    click.echo()
    click.echo("Database Commands:")
    click.echo("  db history       List archived scripts")
    click.echo("  db show          Show script content by ID")
    click.echo("  db export        Export script to file by ID")
    click.echo("  db delete        Delete script by ID")
    click.echo("  db stats         Show database statistics")
    click.echo()


@click.group()
def db():
    """Database management commands"""
    pass


cli.add_command(db)


@db.command('history')
@click.option('--limit', '-n', type=int, default=10, help='Number of records to show')
@click.option('--all', '-a', is_flag=True, help='Show all records')
@click.pass_context
def db_history(ctx, limit, all):
    """List archived scripts from unicorn_pro_history table"""
    config = ctx.obj['config']

    try:
        with HistoryDatabase(config.database.to_database_config()) as db:
            count = db.count()
            if count == 0:
                click.echo(click.style("No records found in database", fg='yellow'))
                return

            if all:
                records = db.get_all()
            else:
                records = db.get_recent(limit)

            click.echo(click.style("="*80, fg='cyan'))
            click.echo(click.style(f"  unicorn_pro_history - {count} total records", fg='cyan', bold=True))
            click.echo(click.style("="*80, fg='cyan'))
            click.echo()

            click.echo(f"{'ID':<6} {'Create Time':<25} {'Script Preview':<45}")
            click.echo("-" * 80)

            for record in records:
                preview = record.script_content.split('\n')[2] if len(record.script_content.split('\n')) > 2 else record.script_content[:60]
                preview = preview.replace('\n', ' ')[:45]
                create_time_str = record.create_time.strftime('%Y-%m-%d %H:%M:%S')
                click.echo(f"{record.id:<6} {create_time_str:<25} {preview:<45}")

            click.echo()
            click.echo(click.style(f"Showing {len(records)} of {count} records", fg='cyan'))

    except Exception as e:
        click.echo(click.style(f"Database error: {e}", fg='red'))
        sys.exit(1)


@db.command('show')
@click.argument('record_id', type=int)
@click.option('--full', '-f', is_flag=True, help='Show full script content')
@click.pass_context
def db_show(ctx, record_id, full):
    """Show script content by ID from unicorn_pro_history"""
    config = ctx.obj['config']

    try:
        with HistoryDatabase(config.database.to_database_config()) as db:
            record = db.get_by_id(record_id)
            if not record:
                click.echo(click.style(f"Record ID {record_id} not found", fg='red'))
                return

            click.echo(click.style("="*80, fg='cyan'))
            click.echo(click.style(f"  Record ID: {record_id}", fg='cyan', bold=True))
            click.echo(click.style("="*80, fg='cyan'))
            click.echo()
            click.echo(f"Create Time: {record.create_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
            click.echo(f"Script Length: {len(record.script_content)} characters")
            click.echo()
            click.echo(click.style("Script Content:", fg='cyan', bold=True))
            click.echo("-" * 80)

            content = record.script_content
            if not full and len(content) > 500:
                content = content[:500] + f"\n... (truncated, use --full to show all)"

            click.echo(content)

    except Exception as e:
        click.echo(click.style(f"Database error: {e}", fg='red'))
        sys.exit(1)


@db.command('export')
@click.argument('record_id', type=int)
@click.option('--output', '-o', default=None, help='Output file path')
@click.pass_context
def db_export(ctx, record_id, output):
    """Export script to file by ID from unicorn_pro_history"""
    config = ctx.obj['config']

    try:
        with HistoryDatabase(config.database.to_database_config()) as db:
            record = db.get_by_id(record_id)
            if not record:
                click.echo(click.style(f"Record ID {record_id} not found", fg='red'))
                return

            if not output:
                output = f"exported_script_{record_id}.sh"

            with open(output, 'w') as f:
                f.write(record.script_content)

            os.chmod(output, 0o755)

            click.echo(click.style(f"Script exported to: {output}", fg='green'))
            click.echo(f"Script length: {len(record.script_content)} characters")

    except Exception as e:
        click.echo(click.style(f"Database error: {e}", fg='red'))
        sys.exit(1)


@db.command('delete')
@click.argument('record_id', type=int)
@click.option('--yes', '-y', is_flag=True, help='Skip confirmation')
@click.pass_context
def db_delete(ctx, record_id, yes):
    """Delete script by ID from unicorn_pro_history"""
    config = ctx.obj['config']

    if not yes:
        click.echo(click.style(f"WARNING: This will permanently delete record ID {record_id}", fg='yellow'))
        if not click.confirm("Are you sure you want to proceed?"):
            click.echo("Delete cancelled")
            return

    try:
        with HistoryDatabase(config.database.to_database_config()) as db:
            success = db.delete_by_id(record_id)
            if success:
                click.echo(click.style(f"Record ID {record_id} deleted successfully", fg='green'))
            else:
                click.echo(click.style(f"Record ID {record_id} not found", fg='red'))

    except Exception as e:
        click.echo(click.style(f"Database error: {e}", fg='red'))
        sys.exit(1)


@db.command('stats')
@click.pass_context
def db_stats(ctx):
    """Show database statistics for unicorn_pro_history"""
    config = ctx.obj['config']

    try:
        with HistoryDatabase(config.database.to_database_config()) as db:
            count = db.count()
            records = db.get_all()

            click.echo(click.style("="*60, fg='cyan'))
            click.echo(click.style("  unicorn_pro_history Statistics", fg='cyan', bold=True))
            click.echo(click.style("="*60, fg='cyan'))
            click.echo()
            click.echo(f"Database Type:     {config.database.db_type}")
            click.echo(f"Database Name:     {config.database.database}")
            if config.database.host:
                click.echo(f"Database Host:     {config.database.host}:{config.database.port or 3306}")
            click.echo(f"Table Name:        unicorn_pro_history")
            click.echo(f"Table Schema:      id, create_time, script_content")
            click.echo(f"Total Records:     {count}")

            if records:
                total_size = sum(len(r.script_content) for r in records)
                avg_size = total_size / len(records)
                first_record = min(records, key=lambda r: r.create_time)
                last_record = max(records, key=lambda r: r.create_time)

                click.echo(f"Total Size:        {total_size:,} bytes")
                click.echo(f"Avg Script Size:   {avg_size:.0f} bytes")
                click.echo(f"First Record:      {first_record.create_time.strftime('%Y-%m-%d %H:%M:%S')}")
                click.echo(f"Last Record:       {last_record.create_time.strftime('%Y-%m-%d %H:%M:%S')}")

            click.echo()

    except Exception as e:
        click.echo(click.style(f"Database error: {e}", fg='red'))
        sys.exit(1)


if __name__ == '__main__':
    cli()
