# Security Policy

## Supported versions

Fijera (formerly PyFiji) is alpha software. Security fixes go into the latest release only.

## Reporting a vulnerability

Please don't open a public issue. Report it privately through GitHub: on this repository's **Security** tab, choose **Report a vulnerability**. You will get a first response within 14 days.

It helps to include the Fijera version (`fijera --version`), your operating system, and a file or script that reproduces the problem.

## What counts

- **Opening files.** Fijera reads image files that may come from anywhere. A crafted file that makes a reader crash, exhaust memory, or run code is a vulnerability.
- **Macros, scripts and plugins run code by design.** An ImageJ macro or a Python script — run through `--batch`, `--macro` or `--eval`, from the Editor, or from a menu — executes with your permissions, exactly as in ImageJ. Installed plugins are ordinary Python code. Only run macros, scripts and plugins you trust. That is not a vulnerability in itself; a way to make Fijera run something the user did not ask it to run is.
