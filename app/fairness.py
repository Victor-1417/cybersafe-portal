"""Keep answer options from giving the answer away.

A common test-taking trick is "pick the longest option". These helpers check that the right
option isn't clearly longer than the others, and give each attempt its own option order."""
import random

LETTERS = "abcd"
MAX_RATIO = 1.25     # right option may be at most 25% longer than the average wrong option


def length_ratio(options, correct):
    i = LETTERS.index(correct)
    wrong = [len(o) for j, o in enumerate(options) if j != i]
    return len(options[i]) / (sum(wrong) / len(wrong)) if wrong and sum(wrong) else 1.0


def length_warning(options, correct):
    """A friendly note for the admin form, or None if the options look balanced."""
    lengths = [len(o) for o in options]
    i = LETTERS.index(correct)
    if length_ratio(options, correct) > MAX_RATIO and lengths[i] == max(lengths):
        return ("Tip: the correct option is much longer than the others, so learners could guess it "
                "by length. Make the wrong options about as detailed as the right one.")
    return None


def option_order(attempt_id, item_id, n=4):
    """A stable shuffled order of option letters for one item in one attempt."""
    order = list(LETTERS[:n])
    random.Random(f"{attempt_id}:{item_id}").shuffle(order)
    return order
