# That's My Git

`tmgit` is an opinionated git wrapper built with [Typer](https://typer.tiangolo.com/) to automate the commands I use the most during my workday to match my workflow.

Hopefully you can find it useful too! :D

## Context

Along the years I've been improving my professional workflow by leveraging scripts and aliases for the terminal. I have published those in [Daily Utils](https://github.com/TiagoMauricio/daily-utils). My current challenge is that I have to manually add those utils to every computer I interact with, so I thought it was an interesting exercise to attempt creating a CLI for general distribution.

## Installation

### Using pip

```bash
pip install tmgit
```

## Contributing

Contributions are welcome.

If you’d like to improve `tmgit`:

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Open a pull request

### Running the tests

With uv and Git on your PATH, run this from the repository root.

```bash
make test
```

The target uses uv to set up the project environment with Python 3.14 and
the locked development dependencies, including pytest. No activation is needed.
Without Make, run `uv run --locked python -m pytest tests` directly.
To run just the send tests, use `uv run --locked python -m pytest tests/test_send.py`.

Pytest discovers the existing `unittest` cases. You can also run them with
`uv run --locked python -m unittest discover -s tests`. The send tests use a temporary Git
repository and mock commits and pushes. No remote or credentials are needed.

---

## License

MIT License

