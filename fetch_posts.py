import argparse
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup


REDDIT = "https://www.reddit.com"
OLD_REDDIT = "https://old.reddit.com"
OAUTH_REDDIT = "https://oauth.reddit.com"
ARCHIVE_POSTS = "https://arctic-shift.photon-reddit.com/api/posts/search"
USER_AGENT = "long-covid-research-LLM-DB-processing/0.1"
REDDIT_HOSTS = {"old.reddit.com", "www.reddit.com", "reddit.com"}
POST_PATH = re.compile(r"/r/([a-z0-9_]+)/comments/([a-z0-9]+)(?:/|$)", re.I)


class FetchError(Exception):
    pass


class RetryableFetchError(FetchError):
    def __init__(self, message, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


class ArchiveTimeout(RetryableFetchError):
    pass


class RateLimitError(RetryableFetchError):
    pass


class RedditAccessError(FetchError):
    pass


def subreddit_name(value):
    name = value.strip().strip("/").lower().removeprefix("r/")
    if not re.fullmatch(r"[a-z0-9_]{2,21}", name):
        raise argparse.ArgumentTypeError("use a subreddit name such as programming or r/programming")
    if name in {"all", "popular", "friends", "mod"}:
        raise argparse.ArgumentTypeError("choose a single community")
    return name


def positive_int(value):
    try:
        number = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if number < 1:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def iso_date(value):
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("use YYYY-MM-DD") from error


def old_reddit_url(subreddit, query):
    base = f"{OLD_REDDIT}/r/{subreddit}"
    if query:
        params = urlencode({"q": query, "restrict_sr": "on", "type": "link"})
        return f"{base}/search/?{params}"
    return f"{base}/new/"


def get_json(session, url, params, source):
    try:
        response = session.get(url, params=params, timeout=25, allow_redirects=False)
    except requests.exceptions.SSLError as error:
        raise FetchError(f"TLS verification failed for {source}.") from error
    except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError) as error:
        raise RetryableFetchError(f"Could not reach {source} ({type(error).__name__}).") from error
    except requests.RequestException as error:
        raise FetchError(f"Could not reach {source} ({type(error).__name__}).") from error

    if response.status_code == 429:
        retry = response.headers.get("Retry-After")
        reset = response.headers.get("X-RateLimit-Reset")
        timing = " Try again later."
        if retry:
            timing = f" Retry-After: {retry}."
        elif reset:
            timing = f" Rate limit resets in about {reset} seconds."
        raise RateLimitError(f"{source} returned HTTP 429 (rate limited).{timing}", retry_seconds(response.headers))
    if response.status_code == 408 or 500 <= response.status_code <= 599:
        raise RetryableFetchError(f"{source} returned HTTP {response.status_code}.", retry_seconds(response.headers))
    if source == "Reddit" and response.status_code in {401, 403}:
        error_type = RedditAccessError if response.status_code == 401 else FetchError
        raise error_type(f"Reddit returned HTTP {response.status_code}. Check OAuth access and scopes.")
    if response.status_code not in {200, 422} or (response.status_code == 422 and source != "Arctic Shift"):
        raise FetchError(f"{source} returned HTTP {response.status_code}.")
    try:
        payload = response.json()
    except ValueError as error:
        raise FetchError(f"{source} returned a non-JSON response.") from error
    if response.status_code == 422:
        message = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(message, str) and ("timeout" in message.lower() or "timed out" in message.lower()):
            delay = retry_seconds(response.headers, include_rate_limit_reset=False)
            raise ArchiveTimeout(f"Arctic Shift timed out. {message}", delay)
        raise FetchError(f"Arctic Shift returned HTTP 422. {message or 'Try a narrower date range.'}")
    return payload


def retry_seconds(headers, *, include_rate_limit_reset=True):
    delays = []
    fields = ("Retry-After",)
    if include_rate_limit_reset:
        fields += ("X-RateLimit-Reset", "X-RateLimit-Reset-At")
    for field in fields:
        value = headers.get(field)
        if not value:
            continue
        try:
            delay = float(value)
            if field == "X-RateLimit-Reset-At":
                if delay > 1e11:
                    delay /= 1000
                delay -= time.time()
        except ValueError:
            try:
                delay = parsedate_to_datetime(value).timestamp() - time.time()
            except (ValueError, TypeError, OverflowError):
                continue
        if 0 <= delay < float("inf"):
            delays.append(delay)
    return max(delays, default=None)


def configure_reddit_session(session):
    token = os.environ.get("REDDIT_ACCESS_TOKEN", "").strip()
    if not token:
        raise FetchError("Set REDDIT_ACCESS_TOKEN for live Reddit, or choose another source.")
    user_agent = os.environ.get("REDDIT_USER_AGENT", "").strip()
    if not user_agent:
        raise FetchError("Set REDDIT_USER_AGENT to identify your approved Reddit client.")
    session.headers.update({"Authorization": f"Bearer {token}", "User-Agent": user_agent})


def api_posts(session, subreddit, query, limit, *, thread_metadata=False):
    url = f"{OAUTH_REDDIT}/r/{subreddit}"
    params = {"raw_json": "1"}
    if query:
        url += "/search"
        params.update(q=query, restrict_sr="true", type="link", sort="relevance")
    else:
        url += "/new"

    posts = {}
    cursors = set()
    while len(posts) < limit:
        params["limit"] = min(100, limit - len(posts))
        payload = get_json(session, url, params, "Reddit")
        try:
            listing = payload["data"]
            children = listing["children"]
            cursor = listing["after"]
            if not isinstance(children, list):
                raise TypeError("children must be a list")
            records = [child["data"] for child in children if child.get("kind") == "t3"]
        except (AttributeError, KeyError, TypeError) as error:
            raise FetchError("Reddit returned an unexpected listing.") from error

        for post in normalize_posts(records, subreddit, "reddit", thread_metadata=thread_metadata):
            posts.setdefault(post["id"], post)
        if not cursor or cursor in cursors or len(posts) >= limit or not children:
            break
        cursors.add(cursor)
        params["after"] = cursor
        time.sleep(1)
    return list(posts.values())[:limit]


def archive_posts(session, subreddit, query, limit, after):
    params = {"subreddit": subreddit, "limit": limit, "sort": "desc"}
    if query:
        params["query"] = query
        if after is None:
            after = datetime.now(timezone.utc).date() - timedelta(days=30)
    if after is not None:
        params["after"] = after.isoformat()

    try:
        records = get_archive_records(session, params)
    except ArchiveTimeout:
        action = "Searching" if query else "Trying"
        print(f"Archive request timed out. {action} up to 100 newest archived posts.", file=sys.stderr)
        time.sleep(2)
        records = get_archive_records(session, {"subreddit": subreddit, "limit": 100, "sort": "desc"})
        posts = normalize_posts(records, subreddit, "arctic-shift")
        if after is not None:
            start = after.isoformat()
            posts = (post for post in posts if post["created_at"] and post["created_at"][:10] >= start)
        if query:
            posts = (post for post in posts if matches_query(post["title"], post["body"], query))
        return unique_posts(posts, limit)
    return unique_posts(normalize_posts(records, subreddit, "arctic-shift"), limit)


def get_archive_records(session, params):
    payload = get_json(session, ARCHIVE_POSTS, params, "Arctic Shift")
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise FetchError("Arctic Shift returned an unexpected listing.")
    return payload["data"]


def unique_posts(records, limit):
    posts = {}
    for post in records:
        posts.setdefault(post["id"], post)
        if len(posts) >= limit:
            break
    return list(posts.values())


def utc_timestamp(timestamp):
    if isinstance(timestamp, (float, int)) and not isinstance(timestamp, bool):
        return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()
    return None


def normalize_posts(records, subreddit, source, *, thread_metadata=False):
    for record in records:
        if not isinstance(record, dict):
            raise FetchError(f"Invalid post record from {source}.")
        body = record.get("selftext") or ""
        if record.get("removed_by_category") or body in ("[removed]", "[deleted]"):
            continue
        post_id = record.get("id")
        title = record.get("title")
        if not post_id or not title or str(record.get("subreddit", "")).lower() != subreddit:
            continue
        path = urlsplit(record.get("permalink") or "").path
        match = POST_PATH.match(path)
        if not match or match.groups() != (subreddit, post_id):
            path = f"/r/{subreddit}/comments/{post_id}/"
        link = record.get("url")
        post = {
            "id": post_id,
            "subreddit": subreddit,
            "title": title,
            "body": body,
            "permalink": f"{REDDIT}{path}",
            "outbound_url": link if link and not record.get("is_self") else None,
            "created_at": utc_timestamp(record.get("created_utc")),
            "score": record.get("score"),
            "comment_count": record.get("num_comments"),
            "source": source,
        }
        if thread_metadata:
            post.update(
                author=record.get("author"),
                reddit_author_id=record.get("author_fullname"),
                flair=record.get("link_flair_text"),
                upvote_ratio=record.get("upvote_ratio"),
                locked=record.get("locked"),
                archived=record.get("archived"),
                edited_at=utc_timestamp(record.get("edited")) if record.get("edited") else None,
                archive_retrieved_at=utc_timestamp(record.get("retrieved_on")),
                crosspost_parent_id=record.get("crosspost_parent"),
                is_self=record.get("is_self"),
                nsfw=record.get("over_18"),
                spoiler=record.get("spoiler"),
                stickied=record.get("stickied"),
            )
        yield post


def search_text(value):
    return " ".join(re.findall(r"[^\W_]+", value.casefold()))


def includes_phrase(text, phrase):
    return f" {phrase} " in f" {text} "


def matches_query(title, body, query):
    needle = " ".join(query.casefold().split())
    return any(needle in " ".join(value.casefold().split()) for value in (title, body))


def html_posts(paths, subreddit, query, limit):
    posts = {}
    for path in paths:
        html = BeautifulSoup(path.read_bytes(), "html.parser")
        cards = html.select("div.thing[data-fullname^='t3_'] a.title, .search-result-link a.search-title")
        if not cards and not html.select_one("#noresults, .search-result-listing .no-results"):
            raise FetchError(f"{path} has no recognizable Old Reddit posts. Save a listing or search results page.")
        for title in cards:
            card = title.find_parent(class_=["thing", "search-result-link"])
            if "promoted" in card.get("class", []) or card.has_attr("data-promoted"):
                continue
            href = card.get("data-permalink") or title.get("href", "")
            url = urlsplit(urljoin(OLD_REDDIT, href))
            match = POST_PATH.match(url.path)
            if not match or url.hostname not in REDDIT_HOSTS:
                continue
            community, post_id = match.groups()
            if community.lower() != subreddit or post_id in posts:
                continue
            body_tag = card.select_one(".usertext-body .md, .search-result-body .md")
            body = ""
            if body_tag:
                for block in body_tag.select("p, li, pre, blockquote, br"):
                    block.insert_after("\n")
                body = body_tag.get_text().strip()
            headline = title.get_text(" ", strip=True)
            if not headline or body in ("[removed]", "[deleted]"):
                continue
            if query and not matches_query(headline, body, query):
                continue
            timestamp = card.select_one("time[datetime]")
            score = card.get("data-score", "")
            comments = card.get("data-comments-count", "")
            link = card.select_one("a.search-link") or title
            destination = urlsplit(urljoin(OLD_REDDIT, link.get("href", "")))
            is_permalink = destination.hostname in REDDIT_HOSTS and destination.path == url.path
            outbound = destination.scheme in {"http", "https"} and not is_permalink
            posts[post_id] = {
                "id": post_id,
                "subreddit": subreddit,
                "title": headline,
                "body": body,
                "permalink": f"{REDDIT}{url.path}",
                "outbound_url": destination.geturl() if outbound else None,
                "created_at": timestamp["datetime"] if timestamp else None,
                "score": int(score) if re.fullmatch(r"-?[0-9]+", score) else None,
                "comment_count": int(comments) if comments.isdecimal() else None,
                "source": "saved-html",
            }
            if len(posts) >= limit:
                return list(posts.values())
    return list(posts.values())


def text_post(post):
    lines = [post["title"], f"r/{post['subreddit']} | {post['permalink']}"]
    if post["created_at"]:
        lines.append(post["created_at"])
    if post["outbound_url"]:
        lines.append(post["outbound_url"])
    if post["body"]:
        lines.extend(("", post["body"]))
    return "\n".join(lines)


def write_export(posts, path, output_format):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            if output_format == "jsonl":
                for post in posts:
                    output.write(json.dumps(post, ensure_ascii=False) + "\n")
            elif posts:
                output.write("\n\n----\n\n".join(map(text_post, posts)) + "\n")
            output.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Export Reddit posts from a single subreddit.")
    parser.add_argument("subreddit", type=subreddit_name, help="name or r/name")
    parser.add_argument("--query", help="optional search term or phrase")
    parser.add_argument("--after", type=iso_date, help="archive only: start date in YYYY-MM-DD")
    parser.add_argument("--limit", type=positive_int, default=25, help="maximum posts (default: 25)")
    parser.add_argument("--format", choices=("jsonl", "txt"), default="jsonl", help="default: jsonl")
    parser.add_argument("--output", type=Path, help="output path (default: timestamped file in exports/)")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--archive", action="store_true", help="use the credential-free Arctic Shift archive")
    source.add_argument("--html", type=Path, action="append", help="import saved Old Reddit HTML (repeatable)")
    source.add_argument("--url", action="store_true", help="print the Old Reddit browser URL and exit")
    args = parser.parse_args()
    query = (args.query or "").strip()
    if args.after and not args.archive:
        parser.error("--after requires --archive")
    if args.url:
        print(old_reddit_url(args.subreddit, query))
        return 0
    if args.archive and args.limit > 100:
        parser.error("Arctic Shift's single-request limit is 100 posts")
    try:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        path = args.output or Path("exports") / f"{args.subreddit}-{stamp}.{args.format}"
        path = path.expanduser()
        if args.html:
            inputs = [item.expanduser() for item in args.html]
            if any(path.resolve() == item.resolve() for item in inputs):
                parser.error("the output path must differ from the input HTML files")
            posts = html_posts(inputs, args.subreddit, query, args.limit)
        else:
            with requests.Session() as session:
                session.headers.update({"User-Agent": USER_AGENT})
                if args.archive:
                    posts = archive_posts(session, args.subreddit, query, args.limit, args.after)
                else:
                    configure_reddit_session(session)
                    posts = api_posts(session, args.subreddit, query, args.limit)

        write_export(posts, path, args.format)
    except (FetchError, OSError) as error:
        print(error, file=sys.stderr)
        return 1

    print(f"Saved {len(posts)} posts to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
