// Deterministic role ideas from recognized skills. The student confirms or edits every one.
const ROLE_SIGNALS = [
  ['Data Analyst', ['sql', 'excel', 'power bi', 'tableau', 'pandas', 'statistics', 'python']],
  ['Software Engineer', ['java', 'python', 'c++', 'go', 'data structures', 'algorithms', 'git']],
  ['Frontend Developer', ['javascript', 'typescript', 'react', 'html', 'css', 'vue', 'angular']],
  ['Backend Developer', ['node.js', 'django', 'flask', 'fastapi', 'spring', 'postgresql', 'mongodb', 'java']],
  ['Machine Learning Engineer', ['machine learning', 'tensorflow', 'pytorch', 'scikit-learn', 'deep learning', 'nlp']],
  ['DevOps Engineer', ['docker', 'kubernetes', 'aws', 'azure', 'gcp', 'linux', 'terraform', 'ci/cd']],
  ['Mobile Developer', ['kotlin', 'swift', 'android', 'flutter', 'react native', 'dart']],
];

export function suggestRoles(skills, limit = 4) {
  const owned = new Set(skills.map((skill) => skill.toLowerCase()));
  return ROLE_SIGNALS
    .map(([role, signals]) => [role, signals.filter((signal) => owned.has(signal)).length])
    .filter(([, score]) => score > 0)
    .sort((first, second) => second[1] - first[1])
    .slice(0, limit)
    .map(([role]) => role);
}
