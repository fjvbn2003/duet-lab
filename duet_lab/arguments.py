"""Argument checks shared by recovery and deployment commands."""

import argparse


class Once(argparse.Action):
    """Never let a later value silently replace a reviewed input."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error(f"Supply {option_string} only once.")
        setattr(namespace, self.dest, values)
