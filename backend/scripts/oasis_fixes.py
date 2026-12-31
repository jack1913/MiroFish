"""Corrects faults of OASIS 0.2.5 that change what the accounts see and say."""

from oasis.social_agent.agent import SocialAgent
from oasis.social_platform.platform_utils import PlatformUtils
from oasis.social_platform.typing import ActionType

from account_memory import limit_memory

INTERVIEW_INSTRUCTION = (
    "You are the person or organization described below. Answer the question in "
    "your own words, from this description and from what you saw, wrote and did in "
    "the discussion. Reply with text only."
)


# OASIS shows only numbers, so nobody could recognise the people they know. The
# numbers are the same on both platforms, and so are the names.
_account_names = {}


def set_account_names(names) -> None:
    _account_names.clear()
    _account_names.update(names)


def _name(user_id) -> str:
    return _account_names.get(user_id, f"User {user_id}")


def _add_comments_to_posts(self, posts_results):
    """Describe posts for a feed.

    The original reads the number of reports only for some kinds of posts. When a
    quote came first, it failed and the account was told that there are no posts.
    """
    cursor = self.db_cursor
    posts = []
    for row in posts_results:
        (post_id, user_id, original_post_id, content, quote_content,
         created_at, num_likes, num_dislikes, num_shares) = row
        post_type = self._get_post_type(post_id)
        if post_type is None:
            continue

        # Comments and ratings of a repost belong to the post it repeats.
        source_id = post_id
        if post_type["type"] != "common":
            cursor.execute("SELECT user_id FROM post WHERE post_id = ?", (original_post_id,))
            original_user_id = cursor.fetchone()[0]
        if post_type["type"] == "repost":
            source_id = post_type["root_post_id"]
            cursor.execute(
                "SELECT content, created_at, num_likes, num_dislikes, num_shares "
                "FROM post WHERE post_id = ?", (source_id,))
            content, created_at, num_likes, num_dislikes, num_shares = cursor.fetchone()
            text = (f"{_name(user_id)} reposted a post from {_name(original_user_id)}. "
                    f"Repost content: {content}. ")
        elif post_type["type"] == "quote":
            text = (f"{_name(user_id)} quoted a post from {_name(original_user_id)}. "
                    f"Quote content: {quote_content}. Original Content: {content}")
        else:
            text = content

        cursor.execute("SELECT num_reports FROM post WHERE post_id = ?", (source_id,))
        num_reports = cursor.fetchone()[0]
        if num_reports >= self.report_threshold:
            text = f"[Warning: This post has been reported {num_reports} times]\n{text}"

        cursor.execute(
            "SELECT comment_id, user_id, content, created_at, num_likes, num_dislikes "
            "FROM comment WHERE post_id = ?", (source_id,))
        comments = [
            {
                "comment_id": comment_id,
                "post_id": source_id,
                "user_id": commenter_id,
                "author": _name(commenter_id),
                "content": comment,
                "created_at": commented_at,
                **self._rating(likes, dislikes),
            }
            for comment_id, commenter_id, comment, commented_at, likes, dislikes
            in cursor.fetchall()
        ]
        posts.append({
            "post_id": post_id,
            "user_id": user_id,
            "author": _name(user_id),
            "content": text,
            "created_at": created_at,
            **self._rating(num_likes, num_dislikes),
            "num_shares": num_shares,
            "num_reports": num_reports,
            "comments": comments,
        })
    return posts


def _rating(self, likes, dislikes):
    if self.show_score:
        return {"score": likes - dislikes}
    return {"num_likes": likes, "num_dislikes": dislikes}


async def _perform_interview(self, interview_prompt: str):
    """Ask one question without adding it to the account's memory.

    The original looks for a heading that its own prompt does not contain, so the
    account was told to act by calling functions, twice, before each question.
    """
    system_prompt = self.system_message.content
    description = system_prompt.split("# SELF-DESCRIPTION", 1)[1]
    description = description.split("# RESPONSE METHOD", 1)[0].strip()
    context, num_tokens = self.memory.get_context()
    response = await self._aget_model_response(
        openai_messages=[
            {"role": "system", "content": f"{INTERVIEW_INSTRUCTION}\n\n{description}"},
            *(message for message in context if message["content"] != system_prompt),
            {"role": "user", "content": interview_prompt},
        ],
        num_tokens=num_tokens,
    )
    content = response.output_messages[0].content
    result = await self.env.action.perform_action(
        {"prompt": interview_prompt, "response": content}, ActionType.INTERVIEW.value)
    return {
        "user_id": self.social_agent_id,
        "content": content,
        "success": result.get("success", False),
    }


def apply_oasis_fixes() -> None:
    PlatformUtils._rating = _rating
    PlatformUtils._add_comments_to_posts = _add_comments_to_posts
    SocialAgent.perform_interview = _perform_interview
    limit_memory(SocialAgent)
