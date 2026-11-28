from __future__ import annotations

import datetime
import logging
import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pelican import Pelican
    from pelican.generators import ArticlesGenerator

from jinja2.utils import url_quote
from markupsafe import Markup

from pelican.contents import Article
from pelican.readers import MarkdownReader  # BaseReader
from pelican.utils import get_date, order_content

from .constants import DEFAULT_MICROBLOG_CATEGORY, LOG_PREFIX

# from pelican.utils import get_date, pelican_open


logger = logging.getLogger(__name__)

_micropost_count = 0


def addMicroArticles(self: ArticlesGenerator) -> None:
    global _micropost_count

    settings = self.settings

    # Author, category, and tags are objects, not strings, so they need to
    # be handled using myBaseReader's process_metadata() function.
    # myBaseReader = BaseReader(settings)
    myMarkdownReader = MarkdownReader(settings)
    myBaseReader = myMarkdownReader

    file_extensions = [
        "txt",
    ] + MarkdownReader.file_extensions

    for post_filename in self.get_files(
        paths=settings["MICROBLOG_FOLDER"], extensions=file_extensions
    ):
        post_full_filename = settings["PATH"] + os.sep + post_filename
        relative_filename = post_full_filename.removeprefix(settings["PATH"])

        content, metadata = myMarkdownReader.read(source_path=post_full_filename)
        # count length on content before adding tag and image links
        linkless_content = content

        new_article_metadata = metadata.copy()

        new_article_metadata = {
            "category": myBaseReader.process_metadata(
                "category",
                settings.get("MICROBLOG_CATEGORY", DEFAULT_MICROBLOG_CATEGORY),
            ),
            # "tags": myBaseReader.process_metadata("tags", "tagA, tagB"),
            "micro": myBaseReader.process_metadata("micro", True),
        }

        try:
            new_article_metadata["author"] = myBaseReader.process_metadata(
                "author", settings["AUTHOR"]
            )
        except KeyError:
            # if author isn't set by either the general settings or the
            # micropost metadata, we don't need to force one
            pass

        try:
            new_article_metadata["date"] = metadata["date"]
        except KeyError:
            try:
                # modified, from pelican.readers.path_metadata() (line 765)
                if settings["DEFAULT_DATE"] == "fs":
                    new_article_metadata["date"] = datetime.datetime.fromtimestamp(
                        os.stat(post_full_filename).st_mtime
                    )
                    new_article_metadata["modified"] = new_article_metadata["date"]
                else:
                    # modified, from pelican.readers.default_metadata() (line 755)
                    if isinstance(settings["DEFAULT_DATE"], str):
                        new_article_metadata["date"] = get_date(
                            settings["DEFAULT_DATE"]
                        )
                    else:
                        new_article_metadata["date"] = datetime.datetime(
                            *settings["DEFAULT_DATE"]
                        )
            except KeyError as e:
                raise KeyError(
                    '%s micropost "%s" has no date. Set the `date:` metadata '
                    "key or the `DEFAULT_DATE` Pelican setting."
                    % (LOG_PREFIX, relative_filename)
                ) from e

        # need to set date before slug
        new_article_metadata["slug"] = settings["MICROBLOG_SLUG"].format(
            **new_article_metadata
        )
        new_article_metadata["title"] = myBaseReader.process_metadata(
            "title", new_article_metadata["slug"]
        )
        new_article_metadata["save_as"] = myBaseReader.process_metadata(
            "save_as", settings["MICROBLOG_SAVE_AS"].format(**new_article_metadata)
        )
        new_article_metadata["url"] = myBaseReader.process_metadata(
            "url", settings["MICROBLOG_URL"].format(**new_article_metadata)
        )

        if "image" in metadata:
            new_article_metadata["image"] = myBaseReader.process_metadata(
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
            new_article_metadata["tags"] = metadata["tags"]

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
        new_article_metadata["char_len"] = post_len

        # print(post_len)

        # NOTE:
        # new_article_metadata is set by pelicanconf.py
        # metadata is set from the microblog post and is given higher precedence below.
        new_article_metadata.update(metadata)

        new_article = Article(
            content,
            new_article_metadata,
            settings=self.settings,
            context=self.context,
        )

        # `source_path` is needed as an attribute, rather than part of the
        # metadata
        new_article.source_path = metadata["source_path"] = post_filename

        # these should be run by the generator, rather than here
        self.add_source_path(new_article)
        self.add_static_links(new_article)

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
