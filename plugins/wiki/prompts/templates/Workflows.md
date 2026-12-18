# Workflows

How to fill each section of a page started from `templates/Workflows`. Fill each section
`tkt wiki template-status` lists; keep *Conventions*.

## Setup

From a fresh clone to a working build: prerequisites with versions, install steps, and any env vars or
local config files to create (name the example file to copy, never real secrets).

## Build and run

How to build, how to run the system locally, and how to tell it is up (a url, a port, a log line).

## Test

How to run all tests, one file, and one test by name, plus anything slow or needing a service, and how to
skip it.

## Check before committing

The commands to run before a commit (format, lint, type check, tests), in order, ideally one command that
runs them all.

## Release

How a version is cut and shipped, or "not applicable" with a reason.

## Recover

How to get back to a clean state when something breaks: clean build outputs, reset local data, rebuild
caches, stop stray processes. Say what each one destroys.
