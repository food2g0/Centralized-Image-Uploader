# VPN / Network Access Restriction Plan (PAUSED)

Goal: restrict RMS (and eventually OmniPawn, ORS) so they're only reachable
from branch/head office networks — not from anywhere else (e.g., someone's
home). Paused to finish the web app first; resume from Phase 1 (redo) when
ready.

## Architecture decided on

- **VPN**: WireGuard, coordinated by **Headscale** (self-hosted, open-source,
  MIT-licensed, drop-in replacement for Tailscale's SaaS control server —
  same `tailscale` client software and same WireGuard protocol on every
  node, just pointed at our own server via `--login-server` instead of
  Tailscale's `login.tailscale.com`). **Changed from Tailscale SaaS** after
  checking actual pricing: Tailscale's free "Personal" plan is non-commercial
  use only and caps tagged resources (its billing category for subnet
  routers, NOT the same as unlimited "user devices") at 50 free then
  $1/month each — at ~300 branches (one subnet-router device per branch)
  that's a real recurring bill, roughly $290+/month at full rollout on a
  paid Tailscale plan. Headscale avoids this entirely: $0/month forever,
  no per-seat or per-tagged-resource billing, since we run the control
  server ourselves.
  - **Tradeoff accepted**: we're responsible for keeping the Headscale
    binary patched and the control-server VM running — no vendor support,
    no hosted admin console (headscale is CLI-first; optional community
    web UIs like `headscale-admin` exist if multiple IT staff want a GUI
    instead of SSH+CLI access).
  - One subnet-router device per branch (not one `tailscale` client per
    employee computer) keeps node count manageable.
- **Headscale server hosting**: a Google Compute Engine `e2-micro` VM inside
  Google Cloud's **Always Free tier** ($0/month). Needs a stable public
  IP/domain reachable by every branch gateway. Living in the same GCP
  project as Cloud Run also simplifies Phase 3 (VPC bridging) below — this
  VM can double as (or sit next to) the GCP-side subnet-router node.
- **Account/access**: admin access to the Headscale server itself (SSH +
  `headscale` CLI, or a community web UI if installed) should go through a
  dedicated shared IT-admin mechanism (shared service account / documented
  SSH key access for the IT team), not one person's personal GCP login —
  same reasoning as the old "don't tie the VPN console to one personal
  inbox" rule, just applied to server access instead of a SaaS account.
- **ORS physical server**: runs Ubuntu. This is the first node on the new
  self-hosted tailnet (head office side) — needs to be re-registered against
  Headscale (see Phase 1 redo below); its prior Tailscale-SaaS registration
  does not carry over, since SaaS Tailscale and self-hosted Headscale are
  separate, non-interoperable control planes even though the client
  software and protocol are identical.
- **RMS backend (Cloud Run)**: Google Cloud Run supports internal-VPC-only
  ingress. Plan is to bridge the tailnet into the GCP VPC via a second
  subnet-router node (can be the same Headscale-hosting VM, or a sibling
  Compute Engine VM in the same VPC), then flip Cloud Run's ingress to
  internal-only. **Do NOT do this until the bridge is tested working** —
  flipping it first would lock everyone out with no way back in except the
  GCP console.
- **RMS frontend (Vercel)**: Vercel can't be restricted to VPN-only traffic
  at the network level (no private-hosting mode). Decision: keep Vercel,
  add a login wall as a secondary friction layer — but this is NOT a real
  security boundary by itself, since the Cloud Run API has its own public
  URL independent of the frontend. The actual boundary is the Cloud Run
  internal-ingress lockdown (Phase 4 below).
- **Important nuance on subnet routers**: a subnet router lets devices
  *already on the tailnet* reach INTO a branch's LAN — not the reverse. For
  branch computers *without* the `tailscale` client installed to reach OUT
  to tailnet resources (e.g., the internal Cloud Run endpoint), one more
  piece is needed per branch: either the branch's router supports adding a
  custom static route to the gateway device, or (more likely, since branch
  routers are probably consumer-grade) each branch computer needs a single
  one-time persistent static-route command added pointing at the local
  gateway device's LAN IP. Not a full client install — just one route
  command, potentially scriptable/pushable if there's any device-management
  tooling across branches.
- **Other apps**: ORS is on a physical server (can be fully network-locked
  — VPN + firewall the DB/API ports directly). OmniPawn is on Vercel +
  Neon (same Vercel frontend limitation as RMS; Neon's private-networking
  options depend on plan tier, not yet investigated). Those two are out of
  scope for this Claude Code project/session — different codebases.

## Phased rollout (safety-ordered — do not skip or reorder)

1. **Foundation — REDO (was done on Tailscale SaaS, now needs redoing on
   Headscale)**. Stand up Headscale on the GCP `e2-micro` free-tier VM,
   re-register the ORS Ubuntu server and an admin laptop against it as
   tailnet nodes, confirm direct peer connectivity (expect similar
   low-ms/0%-loss results to the earlier Tailscale-SaaS test).
2. **Pilot branch** — next step after Phase 1 is redone. Pick one branch,
   install the `tailscale` client (pointed at our Headscale server) on an
   always-on gateway device there, configure it as a subnet router
   advertising that branch's LAN CIDR, approve the route via the `headscale`
   CLI (`headscale routes enable ...`), then test the reverse-direction
   static route from a plain (no-client) branch computer to confirm it can
   reach the tailnet through the gateway.
3. **Bridge into GCP** — set up a Serverless VPC Access connector for Cloud
   Run, stand up (or reuse the Headscale VM as) a second subnet-router node
   advertising the VPC's internal range into the tailnet, verify
   reachability from the pilot branch into the VPC *before* touching Cloud
   Run's ingress setting.
4. **Flip Cloud Run to internal-only ingress** — only after Phase 3 is
   proven working end-to-end. Immediately verify the pilot branch still
   works AND a non-VPN connection (e.g., phone on cellular data) is
   refused.
5. **Roll out** — repeat Phase 2's subnet-router setup for the remaining
   ~299 branches.
6. **Vercel login wall** — add as a secondary layer, only after Phase 4 is
   confirmed solid (not a substitute for it).

## Resuming this later

Pick up at Phase 1 (redo). Nothing from the old Tailscale-SaaS foundation
work carries over except institutional knowledge of the steps — the ORS
Ubuntu server and admin laptop need to be re-joined to the new self-hosted
Headscale tailnet before Phase 2 (pilot branch) can resume. Next concrete
action: provision the GCP `e2-micro` free-tier VM, install Headscale on it,
then re-register the existing nodes.
