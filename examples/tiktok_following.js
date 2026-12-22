#!/usr/bin/env node
// Public TikTok following and follower counts by username, Node 18+.
//
//   export SCRAPINGBEE_API_KEY=...
//   node tiktok_following.js nasa duolingo
//
// Prints one JSON line per username. The list of followed accounts is not on
// the page a signed out visitor gets, so only the numbers are returned.

const API = "https://app.scrapingbee.com/api/v1";
const DATA_RE = /<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>([\s\S]*?)<\/script>/;

async function beeGet(url, apiKey, retries = 3) {
  const query = new URLSearchParams({ url, render_js: "false" });
  let status = 0;
  let body = "";
  let cost = 0;
  for (let attempt = 0; attempt < retries; attempt += 1) {
    try {
      const res = await fetch(`${API}?${query}`, {
        headers: { Authorization: `Bearer ${apiKey}` },
      });
      status = res.status;
      body = await res.text();
      cost = Number(res.headers.get("spb-cost") || 0);
    } catch (err) {
      status = 0;
    }
    if (status && status < 500) break; // ScrapingBee's own 500 is not billed
    await new Promise((resolve) => setTimeout(resolve, 2000 * (attempt + 1)));
  }
  return { status, body, cost };
}

function userDetail(html) {
  const match = DATA_RE.exec(html);
  if (!match) return null; // challenge page, billed, retry
  try {
    return JSON.parse(match[1]).__DEFAULT_SCOPE__["webapp.user-detail"] || null;
  } catch (err) {
    return null;
  }
}

function toInt(value) {
  const n = Number.parseInt(value, 10);
  return Number.isNaN(n) ? null : n;
}

async function followStats(username, apiKey, tries = 3) {
  const handle = username.trim().replace(/^@/, "").toLowerCase();
  const out = { username: handle, status: "pending", attempts: 0, credits: 0 };
  const url = `https://www.tiktok.com/@${encodeURIComponent(handle)}`;
  for (let i = 0; i < tries; i += 1) {
    out.attempts += 1;
    const { status, body, cost } = await beeGet(url, apiKey);
    out.credits += cost;
    const detail = status === 200 ? userDetail(body) : null;
    if (!detail) {
      out.status = status === 200 ? "blocked" : `error_${status}`;
      continue;
    }
    const info = detail.userInfo || {};
    if (!info.user) {
      out.status = "unavailable";
      return out;
    }
    const exact = info.statsV2 || {};
    const rounded = info.stats || {};
    const pick = (key) => toInt(exact[key] ?? rounded[key]);
    out.status = "ok";
    out.nickname = info.user.nickname;
    out.verified = Boolean(info.user.verified);
    out.following = pick("followingCount");
    out.followers = pick("followerCount");
    out.friends = pick("friendCount");
    out.followingVisibility = info.user.followingVisibility ?? null;
    return out;
  }
  return out;
}

async function main() {
  const apiKey = process.env.SCRAPINGBEE_API_KEY;
  if (!apiKey) {
    console.error("set SCRAPINGBEE_API_KEY first");
    process.exit(1);
  }
  const names = process.argv.slice(2);
  if (names.length === 0) {
    console.error("usage: node tiktok_following.js <username> [<username> ...]");
    process.exit(1);
  }
  let credits = 0;
  for (const name of names) {
    const row = await followStats(name, apiKey);
    credits += row.credits;
    console.log(JSON.stringify(row));
  }
  console.log(`credits used: ${credits}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
