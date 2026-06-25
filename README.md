# onto-dms

an ontology-based document management system, targeted to get the fucking 
taxes done more easily

## What is onto-dms?

onto-dms, or shorter odms collects information from paper documents and 
possibly other sources like e-mail and pictures aswell.

## Control it with a CLI tool

use this to create a new ontology:
$ python bin/odms.py onto init -f etc/ontology-minimal2/ontology-minimal2.psv

start web frontend:
$ python bin/odms.py web start --host 127.0.0.1 --port 8000

The web UI shows the ontology tree grouped by owner and category, then overlays
documents from the generated data folders and exposes file metadata such as
timestamps, size, MIME type, and relative storage path.



> Ontologien sind ja eigentlich auch nur Taxonomien mit Hierarchien.
