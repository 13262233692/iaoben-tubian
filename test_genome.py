#!/usr/bin/env python3
import sys
sys.path.insert(0, '.')

from genome import Genome, SHELL_BUILDING_BLOCKS


def test_genome_creation():
    print("Testing genome creation...")
    genome = Genome()
    print(f"  Created genome with {len(genome.genes)} genes")
    print(f"  Genome ID: {genome.id}")
    assert len(genome.genes) > 0
    print("  ✓ Passed")


def test_genome_to_script():
    print("\nTesting genome to shell script conversion...")
    genome = Genome()
    script = genome.to_shell_script()
    print(f"  Script length: {len(script)} chars")
    print(f"  Script preview:\n{script[:200]}...")
    assert "#!/bin/bash" in script
    assert "RESULT_OUTPUT" in script
    print("  ✓ Passed")


def test_mutation():
    print("\nTesting mutation...")
    genome1 = Genome()
    genes_before = genome1.genes.copy()
    genome1.mutate(mutation_rate=1.0)
    genes_after = genome1.genes
    print(f"  Genes before: {len(genes_before)}")
    print(f"  Genes after: {len(genes_after)}")
    print("  ✓ Passed")


def test_crossover():
    print("\nTesting crossover...")
    genome1 = Genome()
    genome2 = Genome()
    child = genome1.crossover(genome2, crossover_rate=1.0)
    print(f"  Parent 1 genes: {len(genome1.genes)}")
    print(f"  Parent 2 genes: {len(genome2.genes)}")
    print(f"  Child genes: {len(child.genes)}")
    assert len(child.genes) > 0
    print("  ✓ Passed")


def test_building_blocks():
    print("\nTesting building blocks...")
    print(f"  Total building blocks: {len(SHELL_BUILDING_BLOCKS)}")
    print(f"  Sample blocks: {SHELL_BUILDING_BLOCKS[:10]}")
    print("  ✓ Passed")


def main():
    print("="*50)
    print("Genome Module Tests")
    print("="*50)

    try:
        test_genome_creation()
        test_genome_to_script()
        test_mutation()
        test_crossover()
        test_building_blocks()

        print("\n" + "="*50)
        print("All tests passed! ✓")
        print("="*50)
    except Exception as e:
        print(f"\nTest failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
