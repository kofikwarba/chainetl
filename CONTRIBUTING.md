# Contributing to ChainETL

Thank you for your interest in contributing to ChainETL! 🎉

We welcome contributions from everyone, whether you're fixing a typo, reporting a bug, or adding a major feature. This guide will help you get started.

---

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [How to Contribute](#how-to-contribute)
- [Development Workflow](#development-workflow)
- [Pull Request Process](#pull-request-process)
- [Adding a New Chain](#adding-a-new-chain)
- [Coding Standards](#coding-standards)
- [Testing Guidelines](#testing-guidelines)
- [Getting Help](#getting-help)

---

## Code of Conduct

By participating in this project, you agree to:
- Be respectful and inclusive of all contributors
- Welcome newcomers and help them get started
- Provide constructive feedback
- Focus on what is best for the community

We're building this project together. Let's make it a great experience for everyone!

---

## Getting Started

### Prerequisites

- **Python 3.11+**
- **PostgreSQL** (for testing)
- **uv** (recommended) or pip
- **Git**

### Fork and Clone

```bash
# Fork the repository on GitHub, then:
git clone https://github.com/YOUR_USERNAME/chainetl.git
cd chainetl
```

### Install Dependencies

```bash
# Install all dependencies including dev tools
uv sync --all-extras

# Or using pip
pip install -e ".[dev]"
```

### Set Up Development Environment

```bash
# Create .env file
cp .env.example .env

# Create test database
createdb chainetl_test

# Edit .env with your config
DATABASE_URL=postgresql://localhost/chainetl_test
ETHEREUM_RPC_URL=https://eth.llamarpc.com
BASE_RPC_URL=https://mainnet.base.org
```

### Run Tests

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=src --cov-report=html
```

If all tests pass, you're ready to start contributing! ✅

---

## How to Contribute

### Reporting Bugs

Found a bug? Please open an issue with:

**Template:**
```markdown
## Bug Description
Clear description of the issue

## Steps to Reproduce
1. Run `chainetl sync --chain ethereum --start-block 18000000`
2. Observe error

## Expected Behavior
Checkpoint should be saved after successful sync

## Actual Behavior
Checkpoint shows as None

## Environment
- OS: macOS 14
- Python: 3.11.5
- ChainETL: main branch (commit abc123)

## Logs
```
[Attach relevant logs here]
```
```

### Suggesting Features

Have an idea? Open an issue with:

**Template:**
```markdown
## Feature Request

**Use Case:**
I want to extract Polygon data for DeFi analytics

**Proposed Solution:**
Add PolygonExtractor that implements BaseExtractor interface

**Alternatives Considered:**
- Using existing Ethereum extractor (doesn't capture Polygon-specific fields)
- Manual RPC calls (not sustainable)

**Priority:**
Medium - would help with our analytics pipeline
```

### Improving Documentation

Documentation improvements are always welcome!
- Fix typos or unclear explanations
- Add examples or tutorials
- Improve code comments
- Update README or guides

Just submit a PR with your changes.

---

## Development Workflow

### 1. Create a Branch

```bash
# For features
git checkout -b feature/add-polygon-support

# For bug fixes
git checkout -b fix/checkpoint-save-issue

# For documentation
git checkout -b docs/update-installation-guide
```

### 2. Make Your Changes

- Write clean, readable code
- Add tests for new functionality
- Update documentation as needed
- Follow existing code patterns

### 3. Test Your Changes

```bash
# Run tests
uv run pytest

# Run specific test file
uv run pytest tests/test_extractors.py

# Check code quality
uv run ruff check .
uv run mypy src/

# Format code
uv run ruff format .
```

### 4. Commit Your Changes

Use conventional commit messages:

```bash
# Features
git commit -m "feat: add Polygon chain support"

# Bug fixes
git commit -m "fix: ensure checkpoint saves after successful sync"

# Documentation
git commit -m "docs: update installation instructions"

# Tests
git commit -m "test: add tests for BaseL2Extractor"

# Refactoring
git commit -m "refactor: simplify RPC client error handling"
```

### 5. Push and Create PR

```bash
git push origin feature/add-polygon-support
```

Then open a Pull Request on GitHub.

---

## Pull Request Process

### Before Submitting

- [ ] Tests pass (`uv run pytest`)
- [ ] Code is linted (`uv run ruff check .`)
- [ ] Type checking passes (`uv run mypy src/`)
- [ ] Code is formatted (`uv run ruff format .`)
- [ ] Documentation is updated (if needed)
- [ ] CHANGELOG is updated (for significant changes)

### PR Template

```markdown
## Description
Brief description of what this PR does

## Changes Made
- Added PolygonExtractor class
- Updated CLI to support `--chain polygon`
- Added tests for Polygon-specific fields

## Testing
- [ ] Added unit tests
- [ ] Tested locally with Polygon testnet
- [ ] All existing tests pass

## Screenshots (if applicable)
[Add screenshots showing new functionality]

## Related Issues
Closes #123
```

### Review Process

1. A maintainer will review your PR
2. Address any feedback or requested changes
3. Once approved, your PR will be merged!

We aim to review PRs within 48 hours. Thank you for your patience!

---

## Adding a New Chain

Adding support for a new EVM-compatible chain takes about 2 hours. Here's how:

### 1. Create the Extractor

Create `src/chainetl/extractors/polygon.py`:

```python
from chainetl.extractors.base import BaseExtractor
from chainetl.models.block import Block
from chainetl.utils.rpc import RPCClient

class PolygonExtractor(BaseExtractor):
    def __init__(self, rpc_url: str):
        self.rpc = RPCClient(rpc_url)
        self._chain_name = "polygon"

    @property
    def chain_name(self) -> str:
        return self._chain_name

    def extract_block(self, block_number: int) -> Block:
        raw_block = self.rpc.call("eth_getBlockByNumber", [hex(block_number), True])
        return Block(
            chain=self.chain_name,
            number=int(raw_block["number"], 16),
            hash=raw_block["hash"],
            parent_hash=raw_block["parentHash"],
            timestamp=int(raw_block["timestamp"], 16),
            gas_used=int(raw_block["gasUsed"], 16),
            gas_limit=int(raw_block["gasLimit"], 16),
        )

    def extract_blocks(self, start_block: int, end_block: int) -> list[Block]:
        return [self.extract_block(i) for i in range(start_block, end_block + 1)]

    def extract_latest_block_number(self) -> int:
        result = self.rpc.call("eth_blockNumber", [])
        return int(result, 16)
```

### 2. Update Config

Add to `src/chainetl/config.py`:

```python
SUPPORTED_CHAINS = {
    "ethereum": ...,
    "base": ...,
    "polygon": {
        "rpc_url_env": "POLYGON_RPC_URL",
        "extractor_class": "PolygonExtractor",
    },
}
```

### 3. Add Tests

Create `tests/test_polygon.py`:

```python
import pytest
from chainetl.extractors.polygon import PolygonExtractor

def test_polygon_extract_block():
    extractor = PolygonExtractor("https://polygon-rpc.com")
    block = extractor.extract_block(50000000)

    assert block.chain == "polygon"
    assert block.number == 50000000
    assert block.hash.startswith("0x")
```

### 4. Update Documentation

- Add Polygon to README supported chains list
- Create `examples/polygon.md` guide
- Update `.env.example` with `POLYGON_RPC_URL`

### 5. Submit PR

That's it! Submit your PR with:
- New extractor class
- Tests
- Documentation
- Example usage

---

## Coding Standards

### Python Style Guide

We follow [PEP 8](https://peps.python.org/pep-0008/) with these tools:
- **Ruff** for linting and formatting
- **mypy** for type checking
- **Pydantic** for data validation

### Code Patterns

**Use type hints:**
```python
# Good
def extract_block(self, block_number: int) -> Block:
    ...

# Bad
def extract_block(self, block_number):
    ...
```

**Use Pydantic models:**
```python
# Good
from pydantic import BaseModel

class Block(BaseModel):
    number: int
    hash: str

# Bad
block = {"number": 123, "hash": "0x..."}
```

**Handle errors gracefully:**
```python
# Good
try:
    block = extractor.extract_block(123)
except RPCError as e:
    logger.error(f"Failed to extract block: {e}")
    raise

# Bad
block = extractor.extract_block(123)  # No error handling
```

---

## Testing Guidelines

### Test Coverage

We aim for **80%+ test coverage**. Current coverage: **89%**

### Writing Tests

**Structure:**
```python
import pytest
from chainetl.extractors.ethereum import EthereumExtractor

class TestEthereumExtractor:
    def test_extract_block_returns_correct_chain(self):
        extractor = EthereumExtractor("https://eth.llamarpc.com")
        block = extractor.extract_block(18000000)
        assert block.chain == "ethereum"

    def test_extract_block_handles_invalid_number(self):
        extractor = EthereumExtractor("https://eth.llamarpc.com")
        with pytest.raises(RPCError):
            extractor.extract_block(-1)
```

**Run tests:**
```bash
# All tests
uv run pytest

# Specific test
uv run pytest tests/test_extractors.py::TestEthereumExtractor::test_extract_block_returns_correct_chain

# With coverage
uv run pytest --cov=src --cov-report=html

# View coverage report
open htmlcov/index.html
```

---

## Getting Help

### Where to Ask Questions

- **GitHub Discussions:** General questions and ideas
- **GitHub Issues:** Bug reports and feature requests
- **README:** Check the FAQ section first

### Community

- Star the repo if you find it useful! ⭐
- Share your use case or project using ChainETL
- Help others by answering questions

---

## Recognition

Contributors are recognized in:
- GitHub contributors list
- Release notes for significant contributions
- Special thanks in README for major features

---

## License

By contributing to ChainETL, you agree that your contributions will be licensed under the Apache 2.0 License.

---

## Thank You!

Your contributions make ChainETL better for everyone. We appreciate your time and effort! 🙏

**Questions?** Feel free to open an issue or start a discussion.

**Ready to contribute?** Fork the repo and start coding! 🚀

---

<div align="center">

**Built by [Kofi](https://github.com/kofikwarba) and contributors like you**

[Report Bug](https://github.com/kofikwarba/chainetl/issues) • [Request Feature](https://github.com/kofikwarba/chainetl/issues) • [Discussions](https://github.com/kofikwarba/chainetl/discussions)

</div>
