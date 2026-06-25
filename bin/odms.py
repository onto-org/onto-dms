"""
odms.py is the control script for the
ontology document management system odms
"""

import argparse
import logging

# ----------------------------------------------------------------------------


def onto_init_command(args):
  """Load ontology configuration and initialize the ontology tree."""

  from onto import import_config, onto_init

  import_config()
  onto_init(args.file)


def web_start_command(args):
  """Start the web frontend."""

  from web import web_start

  web_start(args)


def call_component_action():
    """
    parses the commandline options and
    calls an action function for the component
    """

    parser = argparse.ArgumentParser(
        prog="odms.py",
        description="Command line interface for the ontology document " +
          " management system odms"
    )
    subparsers = parser.add_subparsers(dest="component", required=True)

    # component "onto"
    onto_parser = subparsers.add_parser("onto", help="work on ontologies")
    onto_sub = onto_parser.add_subparsers(dest="action", required=True)

    # component "onto", action "init"
    onto_add_parser = onto_sub.add_parser("init", help="initialize new " +
      "ontology")
    onto_add_parser.add_argument("-f", "--file", required=True,
      help="pipe-seperated-value file")
    onto_add_parser.set_defaults(func=onto_init_command)

    # component "onto", action "empty"
    # component "onto", action "destroy"
    # component "onto", action "rename"
    # component "onto", action "chroot"
    # component "onto", action "import"
    # component "onto", action "export"
    # component "onto", action "list"

    # component "web"
    web_parser = subparsers.add_parser("web", help="control web frontend")
    web_sub = web_parser.add_subparsers(dest="action", required=True)

    # component "web", action "start"
    web_add_parser = web_sub.add_parser("start", help="start web frontend")
    web_add_parser.add_argument("--host", default="127.0.0.1",
      help="bind host for the web server")
    web_add_parser.add_argument("--port", type=int, default=8000,
      help="bind port for the web server")
    web_add_parser.add_argument("-F", "--foreground", action="store_true",
      help="kept for compatibility; server currently runs in foreground")
    web_add_parser.set_defaults(func=web_start_command)

    # component "web", action "stop"
    # component "web", action "logs"



    # ------------------------------------------------------------------------

    args = parser.parse_args()
    args.func(args)

#   #pp(args)
#   if args.component == "onto":
#       if args.action == "init":
#           pp(f"onto/init: {args.file}")
#       elif args.action == "destroy":
#           pp(f"onto/destroy: {args.ontoname}")
#   elif args.component == "web":
#       if args.action == "start":
#           pp("web/start")
#       elif args.action == "stop":
#           pp("web/stop")

# ----------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.info(" %s", __file__ )

    call_component_action()
