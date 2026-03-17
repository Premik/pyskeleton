# PySkeleton

PySkeleton is a Python utility for code analysis and summarization. It parses Python source code to generate a compact overview, which is particularly useful for reducing the context size when working with Large Language Models (LLMs). By providing a summarized version of the code, it helps improve the performance of AI-assisted coding and reduces token usage.

## Quick Start

From your project's root directory, run `pyskel` with the path to your source code:

```bash
uvx pyskel src
```

This will scan all Python files in the `src` directory and create a `skeleton.txt` file inside it. You can then append the content of this file to your LLM prompt.

## Installation

You can install `pyskeleton` from PyPI using your favorite package manager like `pip` or `uv`.

```bash
pip install pyskeleton

uv pip install pyskeleton
```

Alternatively, you can run it directly without a permanent installation:

```bash
pipx run pyskeleton -- --help

uvx pyskel --help
```

Once installed, you can invoke the script:
```bash
pyskel --help
```

## Usage

Run `pyskel` with the path to your source directory/directories. You can use include and exclude patterns to filter the files. The patterns are regular expressions.

For example, to process the `src` directory, including all Python files but excluding test files, and save the output to `skeleton.txt`:

```bash
pyskel src --exclude "_test\.py" -o main_src.txt
```

This will generate a `main_src.txt` file. If you provide an absolute or relative path as output, it will be respected.
See the [examples folder](examples/README.md) for more.
