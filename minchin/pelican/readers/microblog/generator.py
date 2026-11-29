from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pelican import Pelican
    from pelican.generators import ArticlesGenerator

from jinja2.utils import url_quote
from markupsafe import Markup

from pelican.contents import Article
from pelican.readers import (  # BaseReader
    MarkdownReader,
    default_metadata,
    parse_path_metadata,
    path_metadata,
)
from pelican.utils import order_content

from .constants import DEFAULT_MICROBLOG_CATEGORY, LOG_PREFIX

# from pelican.utils import get_date, pelican_open


logger = logging.getLogger(__name__)

_micropost_count = 0


def AddMicroArticles(self: ArticlesGenerator) -> None:
    global _micropost_count

    settings = self.settings

    # Author, category, and tags are objects, not strings, so they need to
    # be handled using myBaseReader's process_metadata() function.
    # myBaseReader = BaseReader(settings)
    MyMarkdownReader = MarkdownReader(settings)
    MyBaseReader = MyMarkdownReader

    file_extensions = [
        "txt",
    ] + MarkdownReader.file_extensions

    for post_filename in self.get_files(
        paths=settings["MICROBLOG_FOLDER"], extensions=file_extensions
    ):
        post_full_filename = settings["PATH"] + os.sep + post_filename  # aka "path"
        relative_filename = post_full_filename.removeprefix(
            settings["PATH"]
        )  # aka "source_path"

        content, reader_metadata = MyMarkdownReader.read(source_path=post_full_filename)
        # same precedence as pelican.readers.Readers.read_file(): DEFAULT_DATE
        # and friends first, then path metadata, then the file's own metadata
        metadata = default_metadata(
            settings=settings, process=MyBaseReader.process_metadata
        )
        metadata.update(
            path_metadata(
                full_path=post_full_filename,
                source_path=relative_filename,
                settings=settings,
            )
        )
        metadata.update(
            parse_path_metadata(
                source_path=relative_filename,
                settings=settings,
                process=MyBaseReader.process_metadata,
            )
        )
        metadata.update(reader_metadata)

        if "date" not in metadata:
            raise KeyError(
                '%s micropost "%s" has no date. Set the `date:` metadata '
                "key or the `DEFAULT_DATE` Pelican setting."
                % (LOG_PREFIX, relative_filename)
            )

        # count length on content before adding tag and image links
        linkless_content = content

        # new_article_metadata = metadata.copy()

        metadata.update(
            {
                "category": MyBaseReader.process_metadata(
                    "category",
                    settings.get("MICROBLOG_CATEGORY", DEFAULT_MICROBLOG_CATEGORY),
                ),
                # "tags": myBaseReader.process_metadata("tags", "tagA, tagB"),
                "micro": MyBaseReader.process_metadata("micro", True),
            }
        )

        try:
            metadata.update(
                {"author": MyBaseReader.process_metadata("author", settings["AUTHOR"])}
            )
        except KeyError:
            # if author isn't set by either the general settings or the
            # micropost metadata, we don't need to force one
            pass

        # need to set date before slug
        metadata["slug"] = settings["MICROBLOG_SLUG"].format(**metadata)
        metadata["title"] = MyBaseReader.process_metadata("title", metadata["slug"])
        metadata["save_as"] = MyBaseReader.process_metadata(
            "save_as", settings["MICROBLOG_SAVE_AS"].format(**metadata)
        )
        metadata["url"] = MyBaseReader.process_metadata(
            "url", settings["MICROBLOG_URL"].format(**metadata)
        )

        if "image" in metadata:
            metadata["image"] = MyBaseReader.process_metadata(
                "image", metadata["image"]
            )

            # add image link to end of content
            image_url = f'{settings["SITEURL"]}'
            image_url += "/" if not settings["SITEURL"].endswith("/") else ""
            image_url += url_quote(metadata["image"])  # Jinja filter "urlencode"

            image_link = (
                f'<a href={image_url} class="microblog-post-image">{image_url}</a>'
            )

            content = content.removesuffix("</p>") + " " + image_link + "</p>"

        if "tags" in metadata:
            # new_article_metadata["tags"] = myBaseReader.process_metadata("tags", metadata["tags"])

            if settings.get("MICROBLOG_APPEND_HASHTAGS", True):
                # metadata["tags"] is already a list of `pelican.urlwrappers.Tag`
                for tag in metadata["tags"]:
                    tag_url = settings["SITEURL"] + "/" + tag.url
                    tag_link = f'<a href="{tag_url}" class="microblog-post-tag">#{tag.name}</a>'

                    content = content.removesuffix("</p>") + " " + tag_link + "</p>"

        # warn if too long
        # ignore added tag and image links here
        safe_content = Markup(linkless_content).striptags()
        post_len = len(safe_content)
        # why the plus six here??
        if post_len > settings["MICROBLOG_MAX_LENGTH"] + 6:
            logger.warning(
                '%s micropost "%s" longer than expected (%s > %s).',
                LOG_PREFIX,
                relative_filename,
                post_len,
                settings["MICROBLOG_MAX_LENGTH"],
            )
        metadata["char_len"] = post_len

        metadata["source_path"] = post_filename

        # print(post_len)

        # NOTE:
        # new_article_metadata is set by pelicanconf.py
        # metadata is set from the microblog post and is given higher precedence below.
        # new_article_metadata.update(metadata)

        new_article = Article(
            content,
            metadata,
            settings=self.settings,
            context=self.context,
            source_path=post_filename,
        )

        # these should be run by the generator, rather than here
        self.add_source_path(new_article)
        self.add_static_links(new_article)

        # print(metadata)

        self.articles.insert(0, new_article)
        _micropost_count += 1

    # apply sorting
    logger.debug(
        '%s sorting order: "%s"',
        LOG_PREFIX,
        settings.get("ARTICLE_ORDER_BY", "reversed-date"),
    )
    self.articles = order_content(
        self.articles, settings.get("ARTICLE_ORDER_BY", "reversed-date")
    )


def pelican_finalized(pelican: Pelican) -> None:
    global _micropost_count
    print(
        "%s Processed %s micropost%s."
        % (LOG_PREFIX, _micropost_count, "s" if _micropost_count != 1 else ""),
    )
