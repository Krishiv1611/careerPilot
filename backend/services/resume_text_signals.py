import re

BULLET_MARKER = re.compile(r"^\s*[-*\u2022\u2013]\s+")
MEASURE_PATTERN = re.compile(
    r"(?<![\w.])(?:[$\u20b9\u20ac]\s*\d+(?:[.,]\d+)*|"
    r"\d+(?:[.,]\d+)*\s*(?:%|(?:x|ms|seconds?|minutes?|hours?|requests?|users?|"
    r"tests?|records?|services?|features?|projects?|members?|repos(?:itories)?|"
    r"endpoints?|deployments?|lines|tickets|teams?|GB|MB|KB|RPS)\b))",
    re.IGNORECASE,
)

