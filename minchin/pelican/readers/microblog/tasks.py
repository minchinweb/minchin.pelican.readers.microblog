"""
Supporting invoke tasks.
"""

import datetime
from pathlib import Path
import sys

from minchin.pelican.readers.microblog import __version__
from minchin.pelican.readers.microblog.constants import (
    DEFAULT_MICROBLOG_FOLDER,
    LOG_PREFIX,
)

try:
    import colorama
    from invoke.context import Context
    from invoke.tasks import task

    from minchin.text import Answers, query_yes_no, subtitle, title
except ImportError:
    raise ImportError(
        f"{LOG_PREFIX} Install `invoke` and `minchin.text` to use interactive post creation."
    )

try:
    from . import pelicanconf
except ImportError:
    pelicanconf = None


@task
def new_upost(ctx):
    """
    Interactively create a new micro post.
    """

    # TODO: Allow setting the configuration file from the command line
    try:
        from pelicanconf import CONTENT
    except ImportError:
        CONTENT = "content"

    # try:
    #     from pelicanconf import POST_FOLDER
    # else:
    #     POST_FOLDER = "posts"

    try:
        from pelicanconf import MICROBLOG_FOLDER
    except ImportError:
        MICROBLOG_FOLDER = DEFAULT_MICROBLOG_FOLDER

    try:
        from pelicanconf import AUTHOR
    except ImportError:
        # import default author from Pelican
        AUTHOR = None

    try:
        from pelicanconf import TZ
    except ImportError:
        TZ = "UTC"

    title(f"Micropost Reader, v{__version__}")
    subtitle("Interactive micropost creator")

    default_folder = Path(CONTENT) / MICROBLOG_FOLDER
    my_folder = input(f"Micropost folder? [{default_folder}] ")
    if my_folder in [None, ""]:
        my_folder = default_folder

    now = datetime.datetime.now()
    default_fn = "{0:%Y%m%d%H%M}.md".format(now)
    my_fn = input(f"Micropost filename? [{default_fn}] ")
    if my_fn in [None, ""]:
        my_fn = default_fn

    q_image = query_yes_no("Include image?", default="no")
    if q_image:
        image_fn = input("Image filename (relative to content): ")
    else:
        image_fn = None

    post_body = input("Micropost body: ")

    my_file = Path(my_folder).resolve() / my_fn

    create_file = Answers.YES
    if my_file.exists():
        create_file = query_yes_no(
            f'File "{my_file}" already exists. Overwrite?', default="yes"
        )

    if not create_file:
        print("Not creating file. Exiting...")
        sys.exit(1)

    print(my_file)
    my_file.touch()

    write_body = [
        f"date: {now}\n",
        f"author: {AUTHOR}\n" if AUTHOR else "",
        f"image: {image_fn}\n" if image_fn else "",
        "\n",
        f"{post_body}\n",
    ]
    my_file.write_text("".join(write_body))

    print(
        "[{}GOOD{}] micropost written!".format(
            colorama.Fore.GREEN, colorama.Style.RESET_ALL
        )
    )


if __name__ == "__main__":
    # Can also run with
    #   python -m minchin.pelican.readers.microblog.tasks
    new_upost(Context())
