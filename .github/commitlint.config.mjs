// The rules of the commit lint (CI job `lint-commits`, dnum-mi/fabnum-cicd lint-commits.yml):
// Conventional Commits, as the reusable workflow's default config writes them. Written here
// rather than inherited (`extends`) so the rules stay visible without following the reusable
// workflow's source; if the CI changes its rules, update this file to match.
//
// Dependabot's messages cannot follow the rules: its subject starts with a capital ("Bump ...")
// and its body is a table or a list of links, with lines far over 100 characters. A squash merge
// makes its pull request title the commit, written the same way. Only a message starting like
// Dependabot's (our dependabot.yml uses the `chore(deps)` prefix) is ignored; a person's commit
// is still checked in full.
export default {
  ignores: [(message) => /^chore\(deps\): bump /i.test(message)],
  rules: {
    "body-leading-blank": [1, "always"],
    "body-max-line-length": [2, "always", 100],
    "footer-leading-blank": [1, "always"],
    "footer-max-line-length": [2, "always", 100],
    "header-max-length": [2, "always", 100],
    "header-trim": [2, "always"],
    "subject-case": [2, "never", ["sentence-case", "start-case", "pascal-case", "upper-case"]],
    "subject-empty": [2, "never"],
    "subject-full-stop": [2, "never", "."],
    "type-case": [2, "always", "lower-case"],
    "type-empty": [2, "never"],
    "type-enum": [
      2,
      "always",
      ["feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore", "revert"],
    ],
  },
};
