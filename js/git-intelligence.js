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
    pushed_at: "2026-12-20T07:23:10.505745+00:00"
  },
  activeBranch: "main",
  headCommit: "d648b67",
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
        "hash": "d648b67",
        "fullHash": "d648b6758632706a2bea8537b796fe586ecc8851",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 12:51:22 +0530",
        "relativeDate": "2 minutes ago",
        "message": "fix(rsvp): sync inline invitation status changes and disable HTML caching on public RSVP page",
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
        "hash": "525e907",
        "fullHash": "525e90732ab2306efdb8f2f7d06c8382514fb218",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 12:45:04 +0530",
        "relativeDate": "8 minutes ago",
        "message": "feat(rsvp): show Thanks view with Update Response for already-confirmed invitees",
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
        "hash": "6822e4d",
        "fullHash": "6822e4dd22e50a1246b05d104daccdd0c3dd53de",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 12:28:35 +0530",
        "relativeDate": "25 minutes ago",
        "message": "feat(invite-tracker): auto-sync RSVP tokens on guest/invite generation and add Sync RSVPs button",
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
        "hash": "357b3a5",
        "fullHash": "357b3a5b879e9b401bd5055f446105c64048b428",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 12:16:30 +0530",
        "relativeDate": "37 minutes ago",
        "message": "style(invite-tracker): refine card padding, table spacing, and elevation for richer look",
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
        "hash": "767af19",
        "fullHash": "767af19ba0a814fbb2724574836be6c9914678a3",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 12:09:42 +0530",
        "relativeDate": "43 minutes ago",
        "message": "fix(invite-tracker): pixel-align topbar, filter rows, queue actions, and template cards across desktop and mobile",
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
        "hash": "d483635",
        "fullHash": "d483635f73e47acddb461eb6625c6dcaf256516f",
        "author": "Akshay Hegade",
        "authorTag": "@arauthub",
        "date": "2026-12-20 01:23:49 -0500",
        "relativeDate": "59 minutes ago",
        "message": "fix(invite-rsvp-public): require RSVP_SYNC_TOKEN for dashboard sync",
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
        "hash": "98e99af",
        "fullHash": "98e99af03dd2a2fa2383923f300bb5007ec02bdd",
        "author": "Abhijeet Raut",
        "authorTag": "@arauthub",
        "date": "2026-12-20 11:58:31 +0530",
        "relativeDate": "55 minutes ago",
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
        "relativeDate": "63 minutes ago",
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
        "relativeDate": "78 minutes ago",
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
        "relativeDate": "2 hours ago",
        "message": "feat(rsvp): separate hardened public RSVP service with unified single-response ceremony form and authenticated sync",
        "type": "feat",
        "badge": "Feat",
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
