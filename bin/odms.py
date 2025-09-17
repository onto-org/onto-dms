"""
odms.py is the control script for the
ontology document management system odms
"""

# pylint: disable=unused-import
from pprint import pprint as pp
import argparse
import logging

from onto import import_config, onto_init, onto_import
from web import web_start

# ----------------------------------------------------------------------------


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
    onto_init_parser = onto_sub.add_parser("init", help="initialize new " +
      "ontology")
    onto_init_parser.add_argument("-f", "--file", required=True,
      help="pipe-seperated-value file")
    onto_init_parser.set_defaults(func=lambda args: onto_init(args.file))

    # component "onto", action "empty"
    # component "onto", action "destroy"
    # component "onto", action "rename"
    # component "onto", action "chroot"
    # component "onto", action "import"
    onto_import_parser = onto_sub.add_parser("import", help="import " +
      " documents")
    #onto_import_parser.add_argument()
    onto_import_parser.set_defaults(func=lambda args: onto_import())

    # component "onto", action "export"
    # component "onto", action "list"
    # component "onto", action "save_owl_file"
    onto_save_owl_file_parser = onto_sub.add_parser("save_owl_file", 
      help="save OWL file")
    #onto_save_owl_file_parser.add_argument()
    onto_save_owl_file_parser.set_defaults(func=lambda args: onto_save_owl_file())

    # component "web"
    web_parser = subparsers.add_parser("web", help="control web frontend")
    web_sub = web_parser.add_subparsers(dest="action", required=True)

    # component "web", action "start"
    web_start_parser = web_sub.add_parser("start", help="start web frontend")
    web_start_parser.add_argument("-F", "--foreground", required=False,
      help="start in foreground")
    web_start_parser.set_defaults(func=web_start)

    # component "web", action "stop"
    # component "web", action "logs"



    # ------------------------------------------------------------------------

    args = parser.parse_args() # parse arguments
    args.func(args)            # call pre-defined function

# ----------------------------------------------------------------------------



if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.info(" %s", __file__ )

    import_config()
    call_component_action()
