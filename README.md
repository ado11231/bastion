<h1 align="center">bastion</h1>

<p align="center">
keeps your mac up to date on a schedule and holds back updates with known security flaws.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.13%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.13+">
  <img src="https://img.shields.io/badge/macOS-only-000000?style=flat-square&logo=apple&logoColor=white" alt="macOS only">
  <img src="https://img.shields.io/badge/version-0.1.0-c678dd?style=flat-square" alt="Version 0.1.0">
  <img src="https://img.shields.io/badge/built%20with-textual-61afef?style=flat-square" alt="Built with Textual">
  <img src="https://img.shields.io/badge/uv-de5fe9?style=flat-square&logo=uv&logoColor=white" alt="uv">
  <img src="https://img.shields.io/badge/ruff-d7ff64?style=flat-square&logo=ruff&logoColor=black" alt="Ruff">
</p>

<p align="center">
  <img src="docs/demo.gif" alt="The bastion menu: Home, Packages and History" width="800">
</p>

## Install

```sh
uv tool install git+https://github.com/ado11231/bastion.git
bastion install
```

## Run

```sh
bastion            # open the menu
bastion run --now  # update everything now
```

## Uninstall

```sh
bastion uninstall
uv tool uninstall bastion
```
