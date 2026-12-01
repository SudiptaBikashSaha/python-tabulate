# Reference verification notes (Rohit)

Verified by reading the abstract, introduction, and conclusion (plus the specific
supporting sections) of each paper. Both report sentences are supported; no
factual correction is needed, though [6] gets a minor wording note below.

## [2] Hilton, Tunnell, Huang, Marinov, Dig. "Usage, Costs, and Benefits of
Continuous Integration in Open-Source Projects." ASE 2016, pp. 426-437.

PDF used: https://mir.cs.illinois.edu/~marinov/publications/HiltonETAL16ContinuousIntegration.pdf
(author's version; page numbers below match the printed ASE'16 proceedings
footer, 426-437, embedded in this PDF).

Report sentence: "Studies of open-source projects report that CI helps teams
release more often and catch problems earlier [2]."

- **"release more often"** - directly supported, and it's the paper's headline
  empirical (not just survey) result:
  - Abstract (p. 426): "we show evidence that supports the claim that CI
    helps projects release more often."
  - Conclusions (p. 435): "Compared to projects that do not use CI, projects
    that use CI: (i) release twice as often, (ii) accept pull requests
    faster, and (iii) have developers who are less worried about breaking
    the build."
- **"catch problems earlier"** - supported, as a developer-reported finding
  (RQ10: "Why do open-source projects choose to use CI?"):
  - p. 432, Table 6 ("Reasons for using CI, as reported by survey
    participants"): "CI helps us catch bugs earlier" is the **second most
    common reason** (79.61% of 442 respondents), after "CI makes us less
    worried about breaking our builds" (87.71%).
  - p. 432, Observation box: "Projects use CI because it helps them catch
    bugs early and makes them less worried about breaking the build."

**Verdict:** Supported. Both halves of the sentence map onto real findings in
the paper - one measured directly (release cadence), one from the developer
survey (catching bugs earlier) - and the report's verb "report" is a good
choice precisely because the second half is self-reported perception rather
than a directly measured outcome. No wording change needed.

## [6] Luo, Hariri, Eloussi, Marinov. "An Empirical Analysis of Flaky Tests."
FSE 2014, pp. 643-653.

PDF used: https://mir.cs.illinois.edu/lamyaa/publications/fse14.pdf (page
numbers below match the printed FSE'14 proceedings footer, 643-653, embedded
in this PDF).

Report sentence: "Flaky tests undermine trust in CI results, and timing,
concurrency and test-order dependence are common causes [6]."

- **"undermine trust in ... results"** - directly supported, in the paper's
  own words:
  - Abstract (p. 643): "Such tests undermine the regression testing as they
    make it difficult to rely on test results."
  - Conclusions, Section 8 (p. 652): "Regression testing is important but can
    be greatly undermined by flaky tests."
- **"timing, concurrency and test-order dependence are common causes"** -
  directly supported by the paper's top finding:
  - p. 644, Finding F.1 (Table 1): "The top three categories of flaky tests
    are Async Wait, Concurrency, and Test Order Dependency."

**Verdict:** Supported, with one wording nuance worth flagging to Sudipta:
  1. The paper studies **regression testing** in general (Apache projects'
     test suites), not CI pipelines specifically - the phrase "continuous
     integration" appears in the paper only inside two bibliography entries
     (citations to Lacoste 2009 and Micco 2013), not in the body text or
     findings. Framing the causes as causes of CI flakiness is a reasonable,
     standard generalization (CI pipelines run regression test suites, so a
     cause of test flakiness is a cause of CI flakiness too), but it is an
     application of the paper's result to CI, not something the paper itself
     states.
  2. "Timing" is our paraphrase of the paper's **"Async Wait"** category
     (tests that fail due to insufficiently synchronized waits/sleeps for
     asynchronous operations) - this is accurate in spirit (Async Wait
     failures are fundamentally about timing/ordering), but if precision
     matters for the Discussion section, consider using the paper's own term
     "Async Wait" alongside or instead of "timing".

**Suggested optional rewording** (not required, just tighter to source):
"Flaky tests undermine trust in regression-test results - a problem that
carries directly into CI, which runs those same test suites - and
asynchronous waits/timing, concurrency, and test-order dependence are the
three most common root causes [6]."
