# Project documentation

## Overview

This repository is a collection of agent-skill packages and related instructions. Each skill is organized in its own directory, while the root README and README_AR.md provide the high-level catalog.

## Adding a skill

Keep each skill self-contained, include a clear `SKILL.md`, describe when it should be used, document required inputs and outputs, and add examples that do not contain secrets. Update the catalog when adding or renaming a skill.

## Quality checklist

Review instructions for ambiguity, conflicting requirements, unsafe actions, missing failure handling, and assumptions about available tools. Test the skill on both a normal request and an edge case before publishing.
