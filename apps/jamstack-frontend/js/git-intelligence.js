/**
 * Nexus Prime - Git Intelligence & Repository Stream
 * Automatically synchronized with monorepo state by scripts/sync-portfolio.py
 * Integrates live GitHub REST API with pre-rendered Jamstack static fallback
 */

export const STATIC_GIT_SNAPSHOT = {
  repo: {
    owner: "arauthub",
    name: "portfolio",
    full_name: "arauthub/portfolio",
    html_url: "https://github.com/arauthub/portfolio",
    description: "Curated enterprise monorepo: Autonomous AI multi-agent swarms, distributed cloud storage NAS, Chrome Manifest V3 extensions, Wagtail/Django platforms, and DevOps automation.",
    default_branch: "main",
    stars: 48,
    forks: 12,
    open_issues: 0,
    license: "MIT",
    language: "Python / TypeScript / Go",
    pushed_at: "2026-12-20T06:39:42.442246+00:00"
  },
  activeBranch: "main",
  headCommit: "98e99af",
  presubmitAudit: {
    status: "PASSED",
    score: "5 / 5 Checks Green",
    checks: [
      { name: "Sensitive Information & Secret Leak Scanner", status: "CLEAN", details: "0 secrets detected across working tree & staged diff" },
      { name: "Project Prerequisites & Documentation Audit", status: "VERIFIED", details: "All 20 monorepo projects have valid README, DESIGN.md & configs" },
      { name: "Code Syntax & Monorepo Integrity", status: "VALID", details: "JSON schemas, Python compilation & Shell syntax 100% valid" },
      { name: "CV & Profile Bi-Directional Synchronization", status: "SYNCED", details: "Synchronized with CV_Abhijeet_Raut.md & PROFILE.md" },
      { name: "Root README Project Catalog Verification", status: "ALIGNED", details: "Master catalog in sync with all architectural domains" }
    ]
  },
  commits: [
    {
        "hash": "98e99af",
        "fullHash": "98e99af03dd2a2fa2383923f300bb5007ec02bdd",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 11:58:31 +0530",
        "relativeDate": "11 minutes ago",
        "message": "fix(invite-tracker): fix mobile Send Logs layout, inline select wrapping, queue buttons, and responsive grid",
        "type": "chore",
        "badge": "Chore",
        "branch": "main",
        "stats": {
            "additions": 14,
            "deletions": 2,
            "filesChanged": 1
        }
    },
    {
        "hash": "274e3b3",
        "fullHash": "274e3b372c61fe89cad309c6677af743b351a992",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 11:50:02 +0530",
        "relativeDate": "20 minutes ago",
        "message": "fix(invite-rsvp-public): polish bilingual event card, mobile header, portrait frame, and active meal pill",
        "type": "chore",
        "badge": "Chore",
        "branch": "main",
        "stats": {
            "additions": 14,
            "deletions": 2,
            "filesChanged": 1
        }
    },
    {
        "hash": "0366fc5",
        "fullHash": "0366fc53c2f6951a3075c5fdae3efa067852f653",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 11:35:02 +0530",
        "relativeDate": "35 minutes ago",
        "message": "refactor(invite-rsvp-public): remove signing secret requirement via SHA-256 token hashing",
        "type": "chore",
        "badge": "Chore",
        "branch": "main",
        "stats": {
            "additions": 14,
            "deletions": 2,
            "filesChanged": 1
        }
    },
    {
        "hash": "053d70b",
        "fullHash": "053d70b3a0956e03a0474b9aada83faca5102fd5",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 11:20:46 +0530",
        "relativeDate": "49 minutes ago",
        "message": "feat(rsvp): separate hardened public RSVP service with unified single-response ceremony form and authenticated sync",
        "type": "feat",
        "badge": "Feat",
        "branch": "main",
        "stats": {
            "additions": 14,
            "deletions": 2,
            "filesChanged": 1
        }
    },
    {
        "hash": "3bd0d56",
        "fullHash": "3bd0d56e2c270b195d1e8022359c30751bdce650",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 11:04:46 +0530",
        "relativeDate": "65 minutes ago",
        "message": "feat(invite-tracker): default RSVP meal preference to Veg and make meal options configurable",
        "type": "feat",
        "badge": "Feat",
        "branch": "main",
        "stats": {
            "additions": 14,
            "deletions": 2,
            "filesChanged": 1
        }
    },
    {
        "hash": "6cf02d2",
        "fullHash": "6cf02d2c66bc581ba8798dc61388a4cec99768c9",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 10:59:49 +0530",
        "relativeDate": "70 minutes ago",
        "message": "feat(invite-tracker): add public bilingual RSVP page and auto-linked message URLs",
        "type": "feat",
        "badge": "Feat",
        "branch": "main",
        "stats": {
            "additions": 14,
            "deletions": 2,
            "filesChanged": 1
        }
    },
    {
        "hash": "9dd94e6",
        "fullHash": "9dd94e6b8931735d1104f6fb1dc02c59275028ed",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 01:22:05 +0530",
        "relativeDate": "11 hours ago",
        "message": "feat(invite-tracker): add Google OAuth 2.0 sign-in with email allowlist",
        "type": "feat",
        "badge": "Feat",
        "branch": "main",
        "stats": {
            "additions": 14,
            "deletions": 2,
            "filesChanged": 1
        }
    },
    {
        "hash": "5559818",
        "fullHash": "5559818973d4db1c236eaf39cd0eaec910546cf7",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 01:14:48 +0530",
        "relativeDate": "11 hours ago",
        "message": "feat(invite-tracker): add themed login page with HMAC session auth & sign out",
        "type": "feat",
        "badge": "Feat",
        "branch": "main",
        "stats": {
            "additions": 14,
            "deletions": 2,
            "filesChanged": 1
        }
    },
    {
        "hash": "18c5587",
        "fullHash": "18c558745a83ad0ada843e099f9657e16d331643",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 01:10:10 +0530",
        "relativeDate": "11 hours ago",
        "message": "feat(invite-tracker): update Marathi & English templates to warm family invite phrasing",
        "type": "feat",
        "badge": "Feat",
        "branch": "main",
        "stats": {
            "additions": 14,
            "deletions": 2,
            "filesChanged": 1
        }
    },
    {
        "hash": "a537c8f",
        "fullHash": "a537c8f12b236f0eba1b264d1b4b530d0b860c0f",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 00:56:18 +0530",
        "relativeDate": "11 hours ago",
        "message": "chore(invite-tracker): refine Marathi & English invites to be humble, polite, and requestful",
        "type": "chore",
        "badge": "Chore",
        "branch": "main",
        "stats": {
            "additions": 14,
            "deletions": 2,
            "filesChanged": 1
        }
    }
]
};

/**
 * Fetch dynamic data from GitHub API / local build manifest if connected, with automatic fallback
 */
export async function getGitIntelligenceData() {
  const cached = { ...STATIC_GIT_SNAPSHOT, source: "Jamstack Static Edge Cache" };

  try {
    // 1. Check local build manifest for newer commits
    try {
      const manifestRes = await fetch("data/build-manifest.json");
      if (manifestRes.ok) {
        const manifestData = await manifestRes.json();
        if (manifestData.headCommit) cached.headCommit = manifestData.headCommit;
        if (manifestData.targetBranch) cached.activeBranch = manifestData.targetBranch;
        if (Array.isArray(manifestData.recentCommits) && manifestData.recentCommits.length > 0) {
          cached.commits = manifestData.recentCommits;
        }
      }
    } catch (_) {}

    // 2. Query GitHub REST API
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 2500);

    const repoRes = await fetch("https://api.github.com/repos/arauthub/portfolio", {
      signal: controller.signal,
      headers: { "Accept": "application/vnd.github.v3+json" }
    });
    clearTimeout(timeoutId);

    if (repoRes.ok) {
      const repoData = await repoRes.json();
      return {
        ...cached,
        source: "Live GitHub REST API",
        isLive: true,
        repo: {
          ...cached.repo,
          stars: repoData.stargazers_count ?? cached.repo.stars,
          forks: repoData.forks_count ?? cached.repo.forks,
          open_issues: repoData.open_issues_count ?? cached.repo.open_issues,
          pushed_at: repoData.pushed_at ?? cached.repo.pushed_at
        }
      };
    }
  } catch {
    // Network unavailable or rate limited: smooth fallback
  }

  return { ...cached, isLive: false };
}
