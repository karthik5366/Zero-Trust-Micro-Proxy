#!/usr/bin/env python3
"""scripts/generate_review_assets.py — ZetaShield V2.3 Enterprise (Review 3)
Generates all 14 publication-grade presentation diagrams inside review-assets/.
Portable across Windows/Linux/macOS using repository-relative paths."""

import os
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT_DIR = os.path.join(REPO_ROOT, "review-assets")
os.makedirs(OUT_DIR, exist_ok=True)


def setup_canvas(title, subtitle=None, figsize=(14, 7.5), dpi=220):
    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    ax.text(50, 96, title, ha="center", va="center", fontsize=16.5, fontweight="bold", color="#0f172a")
    if subtitle:
        ax.text(50, 91.5, subtitle, ha="center", va="center", fontsize=11, color="#475569")
    return fig, ax


def draw_box(
    ax, x, y, w, h, title, subtitle=None, lines=None,
    bg_color="#e2e8f0", border_color="#64748b", text_color="#0f172a",
    title_size=11.5, sub_size=9.5, lw=2.0, corner_rad=1.5
):
    rect = patches.FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.5,rounding_size={corner_rad}",
        linewidth=lw, edgecolor=border_color, facecolor=bg_color
    )
    ax.add_patch(rect)

    if lines:
        ax.text(x + w / 2, y + h - 3.8, title, ha="center", va="top",
                fontsize=title_size, fontweight="bold", color=text_color)
        curr_y = y + h - 8.8
        for line in lines:
            ax.text(x + 1.8, curr_y, line, ha="left", va="top", fontsize=sub_size, color=text_color)
            curr_y -= 4.2
    elif subtitle:
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold", color=text_color)
        ax.text(x + w / 2, y + h * 0.32, subtitle, ha="center", va="center",
                fontsize=sub_size, color=text_color)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold", color=text_color)


def draw_arrow(ax, x1, y1, x2, y2, label=None, color="#2563eb", lw=2.4,
               style="->", rad=0.0, ls="-", label_size=9.5):
    conn = f"arc3,rad={rad}" if rad != 0 else "arc3"
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle=style, linestyle=ls, color=color, lw=lw, connectionstyle=conn)
    )
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(
            mx, my + 1.2, label, ha="center", va="bottom",
            fontsize=label_size, fontweight="bold", color="#1e293b",
            bbox=dict(boxstyle="round,pad=0.22", facecolor="#ffffff", edgecolor="#cbd5e1", lw=1.1, alpha=0.98)
        )


def save_fig(filename):
    out_file = os.path.join(OUT_DIR, filename)
    plt.tight_layout()
    plt.savefig(out_file, dpi=220)
    plt.close()
    print(f"Generated {filename}")


# 01: Flat Network vs ZetaShield V2.3 Enterprise
def render_01():
    fig, ax = setup_canvas(
        "01: Flat Perimeter Networks vs. ZetaShield V2.3 Zero-Trust Mesh",
        "Eliminating East-West Lateral Movement via mTLS SPIFFE IDs, 4-Bridge Isolation & Hop-2 HMAC"
    )
    flat = patches.FancyBboxPatch((3, 6), 44, 80, boxstyle="round,pad=0.8,rounding_size=2.0",
                                  lw=2.5, ls="--", edgecolor="#dc2626", facecolor="#fef2f2")
    ax.add_patch(flat)
    ax.text(25, 82, "TRADITIONAL FLAT NETWORK (L3/L4 Perimeter)", ha="center", va="center",
            fontsize=11.5, fontweight="bold", color="#b91c1c")
    ax.text(25, 78, "Hard Outer Shell, Completely Soft Interior", ha="center", va="center",
            fontsize=9.5, color="#7f1d1d")

    draw_box(ax, 7, 58, 16, 14, "Ingress Edge", "Public Facing", bg_color="#ffedd5", border_color="#f97316")
    draw_box(ax, 28, 58, 16, 14, "Orders API", "Exposed Subnet\nNo Caller Auth", bg_color="#ffedd5", border_color="#f97316")
    draw_box(ax, 28, 20, 16, 14, "Payments API", "Crown Jewel\nTrusted Flat LAN", bg_color="#fee2e2", border_color="#ef4444")
    draw_box(ax, 7, 20, 16, 14, "Compromised Pod", "Stolen API Key\nor Spoofed Header", bg_color="#fecaca", border_color="#dc2626")

    draw_arrow(ax, 23, 65, 28, 65, "Plain HTTP", color="#f97316")
    draw_arrow(ax, 23, 27, 28, 27, "Lateral Exfiltration", color="#dc2626", lw=3.0)
    draw_arrow(ax, 15, 34, 30, 58, "Pivot Attack", color="#dc2626", lw=2.4, rad=0.2)
    ax.text(25, 11, "[RISK] Once inside perimeter, attackers pivot freely across all services",
            ha="center", va="center", fontsize=9.3, fontweight="bold", color="#dc2626")

    zt = patches.FancyBboxPatch((53, 6), 44, 80, boxstyle="round,pad=0.8,rounding_size=2.0",
                                lw=2.5, ls="--", edgecolor="#059669", facecolor="#ecfdf5")
    ax.add_patch(zt)
    ax.text(75, 82, "ZETASHIELD V2.3 ENTERPRISE (NIST SP 800-207)", ha="center", va="center",
            fontsize=11.5, fontweight="bold", color="#047857")
    ax.text(75, 78, "Micro-CA + Lock-Free PBAC + 4-Bridge Containment", ha="center", va="center",
            fontsize=9.5, color="#065f46")

    draw_box(ax, 55.5, 58, 15, 14, "Enrolled SVID", "24h SPIFFE Cert\n(zeta-ca :8445)", bg_color="#e0f2fe", border_color="#0284c7", title_size=11)
    draw_box(ax, 72.5, 44, 15, 26, "zeta-gateway", "mTLS :8443\nAtomic PBAC\nHop-2 HMAC\nSHA-256 Chain", bg_color="#a7f3d0", border_color="#059669", title_size=11.5)
    draw_box(ax, 84, 67, 11.5, 11, "orders", "orders-net\nHMAC Verify", bg_color="#ffedd5", border_color="#f97316", title_size=10, sub_size=8.2)
    draw_box(ax, 84, 34, 11.5, 11, "payments", "pay-net\nHMAC Verify", bg_color="#ffedd5", border_color="#f97316", title_size=10, sub_size=8.2)
    draw_box(ax, 55.5, 20, 15, 14, "Attacker / Spoof", "No Cert or\nRevoked Identity", bg_color="#fecaca", border_color="#dc2626", title_size=10.5)

    draw_arrow(ax, 70.5, 64, 72.5, 60, "mTLS", color="#0284c7", lw=2.4)
    draw_arrow(ax, 87.5, 60, 89.5, 67, "HMAC", color="#059669", lw=2.2)
    draw_arrow(ax, 70.5, 27, 74, 44, "495 TLS Drop", color="#dc2626", lw=2.8)
    ax.text(75, 11, "[SAFE] Zero host ports on backends; unsigned direct calls return 401",
            ha="center", va="center", fontsize=9.3, fontweight="bold", color="#047857")
    save_fig("01_Problem_Flat_Network_vs_Zero_Trust.png")


# 02: System Context & STRIDE Threat Boundaries
def render_02():
    fig, ax = setup_canvas(
        "02: System Context & Dual-Plane Threat Boundaries (V2.3)",
        "Strict Separation: Untrusted Data Ingress (:8443), Loopback Control/CA (:8444/:8445), Internal Bridges"
    )
    z0 = patches.FancyBboxPatch((3, 8), 23, 78, boxstyle="round,pad=0.8,rounding_size=1.5",
                                lw=2.0, ls=":", edgecolor="#94a3b8", facecolor="#f1f5f9")
    ax.add_patch(z0)
    ax.text(14.5, 82, "ZONE 0: UNTRUSTED CALLERS", ha="center", va="center", fontsize=10.5, fontweight="bold", color="#475569")
    draw_box(ax, 5, 58, 19, 17, "Legitimate Workloads", "frontend/orders/payments\nor enroll.py 24h SVIDs", bg_color="#e0f2fe", border_color="#0284c7", title_size=10.5, sub_size=8.8)
    draw_box(ax, 5, 35, 19, 17, "Adversaries (T1-T7)", "No Cert / Forged CA\nPath Traversal / DoS", bg_color="#fee2e2", border_color="#ef4444", title_size=10.5, sub_size=8.8)
    draw_box(ax, 5, 12, 19, 17, "SSH / Admin Tunnel", "127.0.0.1:8444 & :8445\nX-ZetaShield-Admin-Token", bg_color="#fef3c7", border_color="#f59e0b", title_size=10.5, sub_size=8.8)

    z1 = patches.FancyBboxPatch((30, 8), 40, 78, boxstyle="round,pad=0.8,rounding_size=1.5",
                                lw=2.5, ls="-", edgecolor="#2563eb", facecolor="#eff6ff")
    ax.add_patch(z1)
    ax.text(50, 82, "ZONE 1: DUAL-PLANE TRUST ENFORCEMENT", ha="center", va="center", fontsize=10.8, fontweight="bold", color="#1e40af")
    draw_box(ax, 33, 59, 34, 16, "Data Plane Gateway (:8443 Public)", "GetConfigForClient mTLS + SPIFFE SANs\nPath Guard + Atomic PBAC + Rate Limit", bg_color="#dbeafe", border_color="#2563eb", title_size=10.8, sub_size=8.8)
    draw_box(ax, 33, 37, 34, 16, "Control Plane & Cyber-SOC (:8444 Loopback)", "Admin Auth (ConstantTimeCompare) | Kill-Switch\nPolicy Studio (/policy, /approve) + SSE Ledger", bg_color="#e0e7ff", border_color="#4f46e5", title_size=10.8, sub_size=8.8)
    draw_box(ax, 33, 14, 34, 16, "Pure-Go Micro-CA Server (:8445 Loopback)", "Isolated ca-key.pem | Single-Use Join Tokens\nCSR SAN Anti-Spoofing | Revocation-Gated Renew", bg_color="#f3e8ff", border_color="#7c3aed", title_size=10.8, sub_size=8.8)

    z2 = patches.FancyBboxPatch((74, 8), 23, 78, boxstyle="round,pad=0.8,rounding_size=1.5",
                                lw=2.0, ls="--", edgecolor="#059669", facecolor="#ecfdf5")
    ax.add_patch(z2)
    ax.text(85.5, 82, "ZONE 2: INTERNAL BRIDGES", ha="center", va="center", fontsize=10.5, fontweight="bold", color="#047857")
    draw_box(ax, 76, 58, 19, 16, "orders-api (:9091)", "zeta-orders-net (internal)\nHop-2 HMAC Required", bg_color="#d1fae5", border_color="#10b981", title_size=10.5, sub_size=8.8)
    draw_box(ax, 76, 36, 19, 16, "payments-api (:9092)", "zeta-payments-net (internal)\nHop-2 HMAC Required", bg_color="#d1fae5", border_color="#10b981", title_size=10.5, sub_size=8.8)
    draw_box(ax, 76, 14, 19, 16, "SHA-256 Audit Ledger", "audit.log.jsonl (13 fields)\nverifyaudit CLI Proof", bg_color="#f1f5f9", border_color="#64748b", title_size=10.5, sub_size=8.8)

    draw_arrow(ax, 24, 66, 33, 66, "mTLS :8443", color="#0284c7", lw=2.2)
    draw_arrow(ax, 24, 43, 33, 61, "495 / 403", color="#dc2626", lw=2.2)
    draw_arrow(ax, 24, 21, 33, 45, "Admin API", color="#d97706", lw=2.2)
    draw_arrow(ax, 50, 37, 50, 30, "/api/v1/ca/*", color="#7c3aed", lw=2.0)
    draw_arrow(ax, 67, 67, 76, 66, "HMAC Orders", color="#059669", lw=2.2)
    draw_arrow(ax, 67, 61, 76, 44, "HMAC Pay", color="#059669", lw=2.2)
    draw_arrow(ax, 67, 41, 76, 22, "Hash Chain", color="#475569", lw=2.0)
    save_fig("02_System_Context_and_Threat_Boundary.png")


# 03: 4-Container / 4-Bridge Docker Network Isolation
def render_03():
    fig, ax = setup_canvas(
        "03: 4-Container / 4-Bridge Kernel Network Isolation (V2.3)",
        "Only :8443 Ingress Exposed on Host; :8444/:8445 Bound to 127.0.0.1; Backends Internal-Only"
    )
    host = patches.FancyBboxPatch((3, 5), 94, 83, boxstyle="round,pad=1.0,rounding_size=2.0",
                                  lw=2.5, ls="-", edgecolor="#334155", facecolor="#ffffff")
    ax.add_patch(host)
    ax.text(50, 85, "HOST OS / CLOUD VPS (UFW + Docker Kernel Bridges)", ha="center", va="center",
            fontsize=12.5, fontweight="bold", color="#0f172a")

    draw_box(ax, 6, 59, 19, 17, "Public Clients", "0.0.0.0:8443 -> gateway\nOnly Public Port", bg_color="#fef3c7", border_color="#f59e0b", title_size=11, sub_size=9)
    draw_box(ax, 6, 35, 19, 17, "SSH Tunnel / Ops", "127.0.0.1:8444 (SOC)\n127.0.0.1:8445 (CA)", bg_color="#e0e7ff", border_color="#4f46e5", title_size=11, sub_size=9)
    draw_box(ax, 6, 10, 19, 17, "Host Bypass Probe", "curl localhost:9091/9092\nConnection Refused", bg_color="#fee2e2", border_color="#dc2626", title_size=11, sub_size=9)

    draw_box(ax, 34, 46, 24, 32, "zeta-gateway Container",
             "4-Network Router Hub:\n• zeta-ingress-net\n• zeta-ca-net\n• zeta-orders-net (int)\n• zeta-payments-net (int)",
             bg_color="#bae6fd", border_color="#0284c7", title_size=11.5, sub_size=9.2)
    draw_box(ax, 34, 10, 24, 18, "zeta-ca Container",
             "Network: zeta-ca-net\nIsolated ca-key.pem (:ro)\nJoin Token Burn + SVID Sign",
             bg_color="#ede9fe", border_color="#7c3aed", title_size=11, sub_size=8.8)

    draw_box(ax, 68, 57, 25, 20, "zeta-orders (:9091)",
             "zeta-orders-net (internal: true)\nNO Host Ports | NO Payments DNS\nRequires X-ZetaShield-Signature",
             bg_color="#d1fae5", border_color="#059669", title_size=11, sub_size=8.8)
    draw_box(ax, 68, 30, 25, 20, "zeta-payments (:9092)",
             "zeta-payments-net (internal: true)\nNO Host Ports | NO Orders DNS\nRequires X-ZetaShield-Signature",
             bg_color="#d1fae5", border_color="#059669", title_size=11, sub_size=8.8)
    draw_box(ax, 68, 10, 25, 13, "No East-West Bridge",
             "orders !=> payments blocked at kernel",
             bg_color="#fef2f2", border_color="#dc2626", title_size=10.5, sub_size=8.8)

    draw_arrow(ax, 25, 67, 34, 65, "mTLS :8443", color="#0284c7", lw=2.5)
    draw_arrow(ax, 25, 45, 34, 54, "Admin :8444", color="#4f46e5", lw=2.2)
    draw_arrow(ax, 25, 39, 34, 18, "CA :8445", color="#7c3aed", lw=2.2)
    draw_arrow(ax, 38, 46, 38, 28, "zeta-ca-net", color="#7c3aed", lw=2.2)
    draw_arrow(ax, 58, 66, 68, 67, "orders-net + HMAC", color="#059669", lw=2.4)
    draw_arrow(ax, 58, 55, 68, 41, "payments-net + HMAC", color="#059669", lw=2.4)
    draw_arrow(ax, 25, 25, 68, 34, "Blocked (No Port)", color="#dc2626", lw=2.2, ls="--", rad=-0.05)
    save_fig("03_Network_Topology_and_Docker_Isolation.png")


# 04: 4-Hop Sidecar Mesh vs V2.3 Consolidated 2-Hop + Micro-CA Architecture
def render_04():
    fig, ax = setup_canvas(
        "04: 2-Hop Consolidated Data Plane vs. 4-Hop Sidecar Architecture",
        "Evolution from V0.1 4-Hop Proxy Chain (>15ms) to V2.3 Pure-Go Dual-Plane Platform (~0.48ms Seq / 4,625 RPS)"
    )
    ax.text(50, 83.5, "LEGACY V0.1 / HEAVY SIDECAR MESH: 4 Network Hops + Heavy Sidecar RAM Tax",
            ha="center", va="center", fontsize=11, fontweight="bold", color="#b91c1c")
    draw_box(ax, 5, 66, 15, 13, "Caller Pod", "App Code", bg_color="#f1f5f9", border_color="#94a3b8")
    draw_box(ax, 28, 66, 17, 13, "Egress Sidecar", "Envoy (~50MB RAM)", bg_color="#fee2e2", border_color="#ef4444", title_size=10.5)
    draw_box(ax, 55, 66, 17, 13, "Ingress Sidecar", "Envoy (~50MB RAM)", bg_color="#fee2e2", border_color="#ef4444", title_size=10.5)
    draw_box(ax, 80, 66, 15, 13, "Backend Pod", "Target App", bg_color="#f1f5f9", border_color="#94a3b8")
    draw_arrow(ax, 20, 72.5, 28, 72.5, "Hop 1", color="#dc2626", lw=2.0)
    draw_arrow(ax, 45, 72.5, 55, 72.5, "Hop 2 (mTLS)", color="#dc2626", lw=2.0)
    draw_arrow(ax, 72, 72.5, 80, 72.5, "Hop 3-4", color="#dc2626", lw=2.0)
    ax.text(50, 61, "Critique: Excessive cross-hop latency (>4ms - 15ms) and orchestration complexity outside Kubernetes.",
            ha="center", va="center", fontsize=9.8, fontstyle="italic", color="#7f1d1d")

    ax.text(50, 52, "ZETASHIELD V2.3 ENTERPRISE: Consolidated 2-Hop Data Plane + Out-of-Band Micro-CA",
            ha="center", va="center", fontsize=11.5, fontweight="bold", color="#047857")
    draw_box(ax, 7, 18, 22, 26, "Attested Workload",
             "Holds 24h SPIFFE SVID\nEnrolled locally via enroll.py\n(Private key never exported)",
             bg_color="#e0f2fe", border_color="#0284c7", title_size=11.5, sub_size=9.2)
    draw_box(ax, 38, 15, 27, 32, "zeta-gateway (Pure Go)",
             "HOP 1: Strict mTLS (:8443)\n• Lock-free atomic.Pointer PBAC\n• Token-bucket & path guard\n• Injects X-ZetaShield-Signature\n• Non-blocking SHA-256 ledger",
             bg_color="#a7f3d0", border_color="#059669", title_size=12, sub_size=9.0)
    draw_box(ax, 73, 18, 20, 26, "Protected Backend",
             "HOP 2: Isolated Bridge\nVerifies HMAC-SHA256\nRejects unsigned bypass (401)\nThreadingHTTPServer",
             bg_color="#d1fae5", border_color="#10b981", title_size=11.5, sub_size=9.2)

    draw_arrow(ax, 29, 31, 38, 31, "Hop 1: mTLS", color="#0284c7", lw=2.8)
    draw_arrow(ax, 65, 31, 73, 31, "Hop 2: HMAC HTTP", color="#059669", lw=2.8)
    ax.text(50, 7, "[GAIN] ~0.478ms sequential overhead | 4,625.1 RPS (50 workers) | Out-of-band zeta-ca (:8445) keeps PKI off hot path",
            ha="center", va="center", fontsize=10, fontweight="bold", color="#047857",
            bbox=dict(facecolor="#ecfdf5", edgecolor="#059669", boxstyle="round,pad=0.3"))
    save_fig("04_End_to_End_2Hop_Gateway_Architecture.png")


# 05: mTLS Handshake, SPIFFE SAN Extraction & TLS_REJECT Interceptor
def render_05():
    fig, ax = setup_canvas(
        "05: Cryptographic Identity — mTLS, SPIFFE SANs & TLS_REJECT Capture",
        "Zero-Key-Transfer SVIDs Signed by zeta-ca, Validated via GetConfigForClient Before HTTP Parsing"
    )
    draw_box(ax, 4, 46, 27, 36, "1. Strict TLS Listener (:8443)",
             lines=[
                 "• GetConfigForClient loads atomic",
                 "  TLSBundle (zero-downtime reload)",
                 "• RequireAndVerifyClientCert",
                 "• tlsErrorLogWriter catches drops",
                 "• Logs HTTP 495 TLS_REJECT live",
                 "• Per-IP handshake rate guard"
             ], bg_color="#e0f2fe", border_color="#0284c7", title_size=11)

    draw_box(ax, 36.5, 46, 27, 36, "2. SPIFFE SAN Extraction",
             lines=[
                 "• Reads PeerCertificates[0]",
                 "• Extracts X.509 URI SAN:",
                 "  spiffe://zetashield.local/ns/",
                 "  default/sa/<service>",
                 "• Strips caller X-ZetaShield-*",
                 "  headers in Proxy Director"
             ], bg_color="#ede9fe", border_color="#7c3aed", title_size=11)

    draw_box(ax, 69, 46, 27, 36, "3. Downstream HMAC Binding",
             lines=[
                 "• Sets authenticated identity header:",
                 "  X-ZetaShield-Identity",
                 "• Signs Method|Path|Identity with",
                 "  ZS_HMAC_SECRET (SHA-256)",
                 "• Sets X-ZetaShield-Signature",
                 "• Backends 401 if unsigned"
             ], bg_color="#d1fae5", border_color="#059669", title_size=11)

    draw_arrow(ax, 31, 64, 36.5, 64, "Verified Cert", color="#0284c7")
    draw_arrow(ax, 63.5, 64, 69, 64, "SPIFFE ID", color="#7c3aed")

    comp = patches.FancyBboxPatch((4, 8), 92, 32, boxstyle="round,pad=0.8,rounding_size=1.5",
                                  lw=2.0, edgecolor="#64748b", facecolor="#ffffff")
    ax.add_patch(comp)
    ax.text(50, 36, "V2.3 CRYPTOGRAPHIC GUARANTEES AGAINST SPOOFING & KEY THEFT",
            ha="center", va="center", fontsize=11, fontweight="bold", color="#0f172a")
    ax.text(26, 28, "ATTACK 1: Missing or Forged Cert (Tests 2 & 6)", ha="center", va="center",
            fontsize=10, fontweight="bold", color="#dc2626")
    ax.text(26, 19, "Self-signed attacker.pem fails CA verification.\ntlsErrorLogWriter records 495 TLS_REJECT in\nCyber-SOC ledger & audit.log.jsonl.",
            ha="center", va="center", fontsize=9.2, color="#7f1d1d")
    ax.text(74, 28, "DEFENSE 2: CSR Anti-Spoofing (zeta-ca)", ha="center", va="center",
            fontsize=10, fontweight="bold", color="#047857")
    ax.text(74, 19, "Private key generated locally via enroll.py.\nzeta-ca burns token atomically BEFORE parsing\nCSR and ignores spoofed CSR SAN claims.",
            ha="center", va="center", fontsize=9.2, color="#065f46")
    save_fig("05_mTLS_Handshake_and_SPIFFE_SAN_Extraction.png")


# 06: 5-Checkpoint L7 Enforcement Pipeline
def render_06():
    fig, ax = setup_canvas(
        "06: 5-Checkpoint Zero-Trust L7 Request Evaluation Pipeline",
        "Strict Deny-by-Default Evaluation with Revocation Kill-Switch, Traversal Guard & Learning Mode"
    )
    draw_box(ax, 3, 66, 15, 16, "CP1: mTLS SAN", "extractIdentity()\nNo Cert -> 403/495", bg_color="#e0f2fe", border_color="#0284c7", title_size=10.5, sub_size=8.8)
    draw_box(ax, 21.5, 66, 16, 16, "CP2: Path Guard", "isSafePath()\n'..', '\\', '%2e%2e' -> 400", bg_color="#fef3c7", border_color="#f59e0b", title_size=10.5, sub_size=8.8)
    draw_box(ax, 41, 66, 18, 16, "CP3: Kill-Switch", "dynamicRevoked +\nRevokedSet -> 403", bg_color="#fee2e2", border_color="#dc2626", title_size=10.5, sub_size=8.8)
    draw_box(ax, 62.5, 66, 17, 16, "CP4: Atomic PBAC", "Identity+Segment+Verb\nvs. Learning Mode", bg_color="#ede9fe", border_color="#7c3aed", title_size=10.5, sub_size=8.8)
    draw_box(ax, 83, 66, 14, 16, "CP5: Rate & Proxy", "TokenBucket (429)\nHMAC Proxy -> 200/503", bg_color="#d1fae5", border_color="#059669", title_size=10.5, sub_size=8.8)

    draw_arrow(ax, 18, 74, 21.5, 74, "", color="#0284c7")
    draw_arrow(ax, 37.5, 74, 41, 74, "Safe", color="#059669")
    draw_arrow(ax, 59, 74, 62.5, 74, "Active", color="#059669")
    draw_arrow(ax, 79.5, 74, 83, 74, "Match", color="#059669")

    draw_box(ax, 5, 22, 26, 22, "FAIL-CLOSED DENIALS",
             "• Traversal / Null Byte -> 400 Bad Req\n• Revoked Identity -> 403 (even in Learning)\n• Unmapped Flow (Enforce) -> 403 DENY\n• Exceeded Token Bucket -> 429 Rate Limit",
             bg_color="#fee2e2", border_color="#ef4444", title_size=11, sub_size=9.0)
    draw_box(ax, 37, 22, 27, 22, "LEARNING DISCOVERY (SHADOW_DENY)",
             "• Mode = 'learning' (unmapped flow)\n• Captures candidate (ID, Prefix, Method)\n• Shown in Policy Studio UI & CLI 'discover'\n• 1-Click Approve promotes & persists YAML",
             bg_color="#fef3c7", border_color="#d97706", title_size=11, sub_size=9.0)
    draw_box(ax, 70, 22, 26, 22, "VERIFIED ALLOW / FAIL-CLOSED 503",
             "• Pre-warmed ReverseProxy forwards Hop-2\n• Dead upstream returns 503 + ERROR log\n• Every outcome emits 13-field SHA-256 block",
             bg_color="#d1fae5", border_color="#059669", title_size=11, sub_size=9.0)

    draw_arrow(ax, 29.5, 66, 20, 44, "Reject", color="#dc2626", lw=2.0)
    draw_arrow(ax, 50, 66, 25, 44, "Revoked", color="#dc2626", lw=2.0)
    draw_arrow(ax, 69, 66, 51, 44, "Learning Mode", color="#d97706", lw=2.0)
    draw_arrow(ax, 90, 66, 83, 44, "Forward", color="#059669", lw=2.2)

    ax.text(50, 9, "Invariant: Revocations and Path Traversal blocks stay STRICTLY enforced even when Learning Mode is enabled.",
            ha="center", va="center", fontsize=10, fontweight="bold", color="#7f1d1d",
            bbox=dict(facecolor="#fef2f2", edgecolor="#dc2626", boxstyle="round,pad=0.3"))
    save_fig("06_PBAC_Policy_Evaluation_Flowchart.png")


# 07: Lock-Free Atomic Snapshot, Live Policy Studio & Closed-Loop Governance
def render_07():
    fig, ax = setup_canvas(
        "07: Lock-Free Atomic Policy Engine & Closed-Loop Studio (V2.3)",
        "Zero-Contention Reads via atomic.Pointer[GatewaySnapshot] + Live Policy Studio + 1-Click Approval"
    )
    draw_box(ax, 4, 48, 28, 34, "1. Mutation Sources (:8444 / Disk)",
             lines=[
                 "• Disk watcher: 1s os.Stat ModTime",
                 "• Live Editor: POST /api/v1/policy",
                 "• 1-Click Discovery Approve:",
                 "  POST /api/v1/policy/approve",
                 "• Kill-Switch: POST /api/v1/revoke",
                 "• Constant-time Admin Token auth"
             ], bg_color="#e0f2fe", border_color="#0284c7", title_size=10.8)

    draw_box(ax, 36, 48, 28, 34, "2. Validate, Pre-Warm & Swap",
             lines=[
                 "• policyApplyMu serializes writes",
                 "• normalizeAndValidatePolicy()",
                 "• Builds new GatewaySnapshot +",
                 "  pre-warmed ReverseProxy pool",
                 "• activeSnapshot.Store(newSnap)",
                 "• Bad YAML fails closed (400)"
             ], bg_color="#ede9fe", border_color="#7c3aed", title_size=10.8)

    draw_box(ax, 68, 48, 28, 34, "3. Lock-Free Reader Hot Path",
             lines=[
                 "• snap := activeSnapshot.Load()",
                 "• ZERO mutex wait across workers",
                 "• ~10us PBAC lookup in memory",
                 "• In-place os.WriteFile persists",
                 "  to Docker :rw bind-mount cleanly",
                 "• Zero dropped active requests"
             ], bg_color="#d1fae5", border_color="#059669", title_size=10.8)

    draw_arrow(ax, 32, 65, 36, 65, "Candidate", color="#0284c7")
    draw_arrow(ax, 64, 65, 68, 65, "Atomic Ptr Swap", color="#7c3aed")

    tbox = patches.FancyBboxPatch((4, 10), 92, 28, boxstyle="round,pad=0.8,rounding_size=1.5",
                                  lw=2.0, edgecolor="#059669", facecolor="#ecfdf5")
    ax.add_patch(tbox)
    ax.text(50, 33, "CLOSED-LOOP GOVERNANCE: OBSERVE IN LEARNING -> PROMOTE IN 1 CLICK -> ENFORCE ON DISK",
            ha="center", va="center", fontsize=10.8, fontweight="bold", color="#047857")
    draw_box(ax, 7, 13, 25, 14, "Step 1: Learn", "POST /api/v1/mode {learning}\nCaptures SHADOW_DENY", bg_color="#fef3c7", border_color="#d97706", title_size=10, sub_size=8.8)
    draw_box(ax, 37.5, 13, 25, 14, "Step 2: Approve", "SOC UI 1-Click Approve &\nDeploy (/api/v1/policy/approve)", bg_color="#dbeafe", border_color="#2563eb", title_size=10, sub_size=8.8)
    draw_box(ax, 68, 13, 25, 14, "Step 3: Persist", "Swaps snapshot + os.WriteFile\nUpdates policyLastMod safely", bg_color="#d1fae5", border_color="#059669", title_size=10, sub_size=8.8)
    draw_arrow(ax, 32, 20, 37.5, 20, "", color="#059669")
    draw_arrow(ax, 62.5, 20, 68, 20, "", color="#059669")
    save_fig("07_Hot_Reload_Engine_State_Machine.png")


# 08: Micro-CA Enrollment & Request Lifecycle Sequence Diagram
def render_08():
    fig, ax = setup_canvas(
        "08: V2.3 Automated Micro-CA Attestation & Request Lifecycle",
        "Zero-Key-Transfer Workload Enrollment (zeta-ca :8445) -> Data Plane mTLS (:8443) -> Hash-Chained Ledger"
    )
    cols = [10, 31, 52, 72, 90]
    names = ["Operator / UI", "Workload\n(enroll.py)", "Micro-CA\n(zeta-ca :8445)", "Gateway\n(mTLS :8443)", "Backend +\nAudit Ledger"]
    for c, n in zip(cols, names):
        draw_box(ax, c - 8.5, 80, 17, 8, n, bg_color="#e2e8f0", border_color="#475569", title_size=9.5)
        ax.plot([c, c], [10, 80], ls="--", color="#cbd5e1", lw=1.6)

    def seq(y, x1, x2, msg, color="#2563eb", ret=False):
        ls = "--" if ret else "-"
        ax.annotate("", xy=(x2, y), xytext=(x1, y),
                    arrowprops=dict(arrowstyle="->", linestyle=ls, color=color, lw=2.0))
        ax.text((x1 + x2) / 2, y + 1.0, msg, ha="center", va="bottom", fontsize=8.6, fontweight="bold", color=color,
                bbox=dict(facecolor="#ffffff", edgecolor="#e2e8f0", boxstyle="round,pad=0.15"))

    seq(73, 10, 52, "1. POST /ca/v1/tokens (Admin Token, 5m single-use zs_join_...)", "#7c3aed")
    seq(65, 52, 31, "2. One-Time Join Token delivered -> Generate Local RSA Key + CSR", "#7c3aed", True)
    seq(57, 31, 52, "3. POST /ca/v1/sign (Token + CSR) -> Burn Token BEFORE Signing", "#0284c7")
    seq(49, 52, 31, "4. Return 24h SPIFFE SVID + ca.pem (Replays -> 401; Spoof SAN stripped)", "#059669", True)
    seq(41, 31, 72, "5. mTLS Request + SPIFFE SAN Verification (:8443)", "#0284c7")
    seq(33, 72, 90, "6. Atomic PBAC + Rate Limit -> Hop-2 HMAC Signed Proxy Dispatch", "#059669")
    seq(25, 90, 31, "7. HTTP Response (200 OK / 403 / 503 Fail-Closed)", "#059669", True)
    seq(16, 72, 90, "8. Non-blocking Channel -> SHA-256 Block + SSE Stream", "#475569")

    ax.text(50, 5.5, "Renewal Guard (/ca/v1/renew): zeta-ca queries Gateway /api/v1/status and blocks revoked identities with 403 Forbidden.",
            ha="center", va="center", fontsize=9.5, fontweight="bold", color="#1e3a8a",
            bbox=dict(facecolor="#eff6ff", edgecolor="#3b82f6", boxstyle="round,pad=0.25"))
    save_fig("08_Request_Lifecycle_Sequence_Diagram.png")


# 09: 6-Pillar Enterprise Verifier & 7-Test Adversarial Matrix
def render_09():
    fig, ax = setup_canvas(
        "09: 6-Pillar Master Verifier & 7-Test Adversarial Matrix (V2.3)",
        "Executed via 'make verify-all' (scripts/verify_enterprise.py) on Local 4-Container Mesh & AWS EC2"
    )
    headers = ["Pillar", "Security Proof Scope", "Assertions Verified", "Local Mesh", "AWS EC2"]
    rows = [
        ["Pillar 1", "7-Test mTLS & PBAC Matrix", "[200, TLS_REJECT, 403, 403, 200, TLS_REJECT, 503]", "PASS (7/7)", "PASS (7/7)"],
        ["Pillar 2", "4-Bridge Isolation + Hop-2 HMAC", "Host ports refused (9091/9092), EW blocked, Hop-2 -> 401", "PASS", "SKIP (--skip-docker)"],
        ["Pillar 3", "Micro-CA Attestation & Replay", "Mint token -> enroll.py CSR -> replay 401 -> mTLS 403", "PASS", "PASS"],
        ["Pillar 4", "Control Auth & 1-Click Kill-Switch", "Unauth control 401 -> revoke 403 -> unrevoke 200 OK", "PASS", "PASS"],
        ["Pillar 5", "Learning Mode Discovery & Reset", "learning SHADOW_DENY 200 + rule capture -> enforce 403", "PASS", "PASS"],
        ["Pillar 6", "SHA-256 Ledger Integrity", "Status API attestation + /app/verifyaudit chain check", "PASS (203 blks)", "PASS (44 blks)"],
    ]
    cx = [4, 15, 42, 74, 86]
    cw = [10, 26, 31, 11, 11]
    y = 78
    for i, h in enumerate(headers):
        ax.add_patch(patches.FancyBboxPatch((cx[i], y), cw[i], 7, boxstyle="round,pad=0.2,rounding_size=0.5",
                                            lw=1.4, edgecolor="#0f172a", facecolor="#0f172a"))
        ax.text(cx[i] + cw[i] / 2, y + 3.5, h, ha="center", va="center", fontsize=10, fontweight="bold", color="#ffffff")

    y -= 9.5
    for row in rows:
        for i, val in enumerate(row):
            bg = "#ecfdf5" if "PASS" in val else ("#fef3c7" if "SKIP" in val else "#ffffff")
            ec = "#059669" if "PASS" in val else ("#d97706" if "SKIP" in val else "#cbd5e1")
            tc = "#047857" if "PASS" in val else ("#b45309" if "SKIP" in val else "#0f172a")
            ax.add_patch(patches.FancyBboxPatch((cx[i], y), cw[i], 7.5, boxstyle="round,pad=0.2,rounding_size=0.5",
                                                lw=1.0, edgecolor=ec, facecolor=bg))
            ax.text(cx[i] + cw[i] / 2, y + 3.75, val, ha="center", va="center",
                    fontsize=8.8, fontweight="bold" if i in (0, 3, 4) else "normal", color=tc)
        y -= 9.5

    ax.text(50, 10, "Continuous Go Race-Detector CI (.github/workflows/ci.yml): 0 data races across data-plane-proxy & control-plane/ca-server",
            ha="center", va="center", fontsize=10.2, fontweight="bold", color="#047857",
            bbox=dict(facecolor="#d1fae5", edgecolor="#059669", boxstyle="round,pad=0.35"))
    save_fig("09_The_7_Test_Adversarial_Suite_Matrix.png")


# 10: Tamper-Evident 13-Field SHA-256 Hash-Chained Audit Ledger
def render_10():
    fig, ax = setup_canvas(
        "10: Tamper-Evident SHA-256 Merkle-Style Audit Ledger (V2.3)",
        "13-Field Immutable JSONL Schema, Disk Tail Recovery Across Restarts & cmd/verifyaudit Proof"
    )
    jbox = patches.FancyBboxPatch((4, 24), 54, 60, boxstyle="round,pad=0.8,rounding_size=1.5",
                                  lw=2.5, edgecolor="#334155", facecolor="#0f172a")
    ax.add_patch(jbox)
    ax.text(31, 80, "SAMPLE BLOCK: deploy/logs/audit.log.jsonl", ha="center", va="center",
            fontsize=10.8, fontweight="bold", color="#38bdf8")

    jtxt = (
        "{\n"
        '  "index": 44,\n'
        '  "timestamp": "2026-11-29T05:07:12Z",\n'
        '  "client_ip": "172.28.0.1:54210",\n'
        '  "identity": "spiffe://zetashield.local/.../orders-service",\n'
        '  "target_backend": "none",\n'
        '  "method": "GET",\n'
        '  "path": "/payments/balance",\n'
        '  "status_code": 403,\n'
        '  "decision": "DENY",\n'
        '  "reason": "no matching ALLOW rule (deny-by-default)",\n'
        '  "duration_us": 14,\n'
        '  "prev_hash": "9c82a10f...b712",\n'
        '  "entry_hash": "e41f8c30...2a91"\n'
        "}"
    )
    ax.text(6.5, 74, jtxt, ha="left", va="top", fontfamily="monospace", fontsize=8.8, color="#f8fafc", linespacing=1.22)

    draw_box(ax, 62, 66, 34, 18, "Cryptographic Hash Chaining",
             "SHA-256(Index|TS|IP|ID|Backend|\nMethod|Path|Code|Dec|Reason|us|Prev)\nModifying 1 byte breaks all hashes",
             bg_color="#e0f2fe", border_color="#0284c7", title_size=10.5, sub_size=8.8)
    draw_box(ax, 62, 45, 34, 18, "Crash Recovery & Non-Blocking I/O",
             "Buffered channel (10,000 cap) + worker\nStartup scans tail block to resume\nindex & prev_hash seamlessly",
             bg_color="#d1fae5", border_color="#059669", title_size=10.5, sub_size=8.8)
    draw_box(ax, 62, 24, 34, 18, "SOC Forensic Modal & Verifier",
             "Live SSE push to Cyber-SOC UI\nOffline audit proof via:\n/app/verifyaudit (go run ./cmd/verifyaudit)",
             bg_color="#ede9fe", border_color="#7c3aed", title_size=10.5, sub_size=8.8)

    ax.text(50, 11, "Tamper Detection Unit Test (policy_test.go): Mutating 1 character in test_audit.log.jsonl triggers immediate verify failure.",
            ha="center", va="center", fontsize=10, fontweight="bold", color="#1e3a8a",
            bbox=dict(facecolor="#eff6ff", edgecolor="#2563eb", boxstyle="round,pad=0.3"))
    save_fig("10_Forensic_Audit_Log_JSONL_Architecture.png")


# 11: Empirical Benchmarks (Concurrent 50 Workers + Sequential Baseline)
def render_11():
    fig, ax = setup_canvas(
        "11: Empirical Performance — Concurrent Stress & Sequential Latency",
        "Measured via Go Engine (cmd/loadtest): 50 Concurrent Workers (2,000 Reqs) & 500 Sequential Calls"
    )
    draw_box(ax, 5, 52, 43, 31, "CONCURRENT BENCHMARK (50 Workers, 2,000 Reqs)",
             lines=[
                 "• Direct Backend  : 7,518.3 RPS | P50: 3.74ms",
                 "                    P95: 10.05ms | P99: 121.17ms",
                 "• ZetaShield V2.3 : 4,625.1 RPS | P50: 5.65ms",
                 "                    P95: 32.55ms | P99: 133.21ms",
                 "• Reliability     : 100.00% 200 OK | 0 Errors",
                 "• Concurrent Overhead: +1.915ms median P50"
             ], bg_color="#d1fae5", border_color="#059669", title_size=10.8, sub_size=9.2)

    draw_box(ax, 52, 52, 43, 31, "SEQUENTIAL ENFORCEMENT TAX (500 Reqs)",
             lines=[
                 "• Direct Baseline : 0.58ms Mean | 0.58ms P50",
                 "• ZetaShield V2.3 : ~1.06ms Mean | ~1.06ms P50",
                 "• Net Security Tax: ~0.478ms P50 overhead",
                 "  (20% faster than V1.0 ~0.60ms via atomic.Pointer)",
                 "• Atomic PBAC Lookup: ~10us (0 lock contention)",
                 "• Multi-Threaded Python Backend: QUIET_LOGS=1"
             ], bg_color="#e0f2fe", border_color="#0284c7", title_size=10.8, sub_size=9.2)

    draw_box(ax, 5, 16, 90, 28, "WHAT IS INCLUDED IN THAT 0.48ms - 1.92ms ENFORCEMENT BUDGET",
             lines=[
                 "1. Strict mTLS connection validation & X.509 certificate chain verification against Root CA",
                 "2. SPIFFE URI SAN extraction + L7 path traversal validation + real-time kill-switch check",
                 "3. Lock-free atomic.Pointer policy evaluation + sync.Map per-identity token bucket check",
                 "4. Hop-2 HMAC-SHA256 signature generation (Method|Path|Identity) + persistent TCP pool forward",
                 "5. Non-blocking SHA-256 hash-chained audit logging + live Cyber-SOC SSE telemetry broadcast"
             ], bg_color="#f1f5f9", border_color="#64748b", title_size=10.8, sub_size=9.2)

    ax.text(50, 8, "Command: cd data-plane-proxy && ZS_DEFAULT_RATE_LIMIT=50000 ZS_DEFAULT_BURST=10000 go run ./cmd/loadtest -n 2000 -c 50",
            ha="center", va="center", fontsize=9.2, fontfamily="monospace", color="#1e293b")
    save_fig("11_Latency_Overhead_Benchmark_Comparison.png")


# 12: Design Evolution V0.1 -> V2.3 Enterprise (Review 3)
def render_12():
    fig, ax = setup_canvas(
        "12: Architecture Evolution (V0.1 -> V1.0 -> V2.0 -> V2.3 Enterprise)",
        "Systematic Engineering Progression from Phase 1 Prototype to Review 3 Micro-CA & Cloud Platform"
    )
    phases = [
        ("V0.1 (Review 1)", "4-Hop Sidecar Stub",
         ["• Python/SQLite control stub", "• 4 proxy hops (>15ms)", "• Single backend prototype", "• Review 1: 'Too heavy/slow'"],
         "#fee2e2", "#ef4444"),
        ("V1.0 - V2.0 (Rev 2)", "2-Hop Docker Mesh",
         ["• Pure-Go L7 proxy (~0.60ms)", "• mTLS + SPIFFE SANs", "• Docker zeta-net + 19 tests", "• OpenSSL bash bootstrap"],
         "#fef3c7", "#f59e0b"),
        ("V2.1 - V2.2 (Phase II)", "Enterprise + Cyber-SOC",
         ["• atomic.Pointer + Hop-2 HMAC", "• SHA-256 ledger + Kill-Switch", "• Policy Studio + 4,625 RPS", "• AWS Cloud VPS bootstrap"],
         "#dbeafe", "#2563eb"),
        ("V2.3 (Review 3)", "Micro-CA & 6-Pillar Proof",
         ["• Pure-Go zeta-ca (:8445)", "• Join tokens + SAN anti-spoof", "• enroll.py local CSR keygen", "• 6-pillar verify_enterprise.py"],
         "#d1fae5", "#059669"),
    ]
    for i, (t, sub, items, bg, bc) in enumerate(phases):
        x = 3 + i * 24.2
        draw_box(ax, x, 26, 21.5, 52, t, subtitle=sub, lines=items,
                 bg_color=bg, border_color=bc, title_size=10.5, sub_size=8.8)
        if i < 3:
            draw_arrow(ax, x + 21.5, 52, x + 24.2, 52, "", color="#2563eb", lw=2.2)

    ax.text(50, 12, "Release Milestone: Annotated Tag v2.3-enterprise | Dual-Module Go -race CI Green | Live AWS EC2 Verified",
            ha="center", va="center", fontsize=10.2, fontweight="bold", color="#047857",
            bbox=dict(facecolor="#ecfdf5", edgecolor="#059669", boxstyle="round,pad=0.35"))
    save_fig("12_Design_Evolution_V01_to_V23.png")


# 13: Go Concurrency & Internals Across Both Modules
def render_13():
    fig, ax = setup_canvas(
        "13: Dual-Module Pure-Go Concurrency & Internals (-race Verified)",
        "Lock-Free Atomic Swaps, Non-Blocking Audit & Broadcast Channels, and Mutex-Protected Token Burn"
    )
    draw_box(ax, 4, 48, 29, 34, "Data Plane Ingress (:8443)",
             lines=[
                 "• GetConfigForClient reads",
                 "  activeTLSBundle atomic.Pointer",
                 "• StartCertWatcher hot-swaps x509",
                 "• Shared http.Transport pool",
                 "  (256 max idle, 100/host)",
                 "• Zero dropped TLS connections"
             ], bg_color="#e0f2fe", border_color="#0284c7", title_size=10.8)

    draw_box(ax, 35.5, 48, 29, 34, "Lock-Free State & Audit",
             lines=[
                 "• activeSnapshot atomic.Pointer",
                 "• identityLimiters sync.Map",
                 "• dynamicRevoked sync.Map",
                 "• audit.entryChan (10,000 buf)",
                 "• Drop-safe SSE fan-out subscribers",
                 "• Go -race test PASS (0 races)"
             ], bg_color="#ede9fe", border_color="#7c3aed", title_size=10.8)

    draw_box(ax, 67, 48, 29, 34, "Micro-CA Module (ca-server)",
             lines=[
                 "• Zero external dependencies",
                 "• Mutex deletes Join Token BEFORE",
                 "  CSR parsing (10-goroutine replay",
                 "  test -> 1 OK, 9 x 401)",
                 "• RSA-4096 Root CA isolation",
                 "• Queries GW before SVID renewal"
             ], bg_color="#d1fae5", border_color="#059669", title_size=10.8)

    draw_arrow(ax, 33, 65, 35.5, 65, "Goroutine", color="#0284c7")
    draw_arrow(ax, 64.5, 65, 67, 65, "/api/v1/ca/*", color="#7c3aed")

    draw_box(ax, 4, 14, 92, 24, "CI RACE-DETECTOR PROOF (.github/workflows/ci.yml on ubuntu-latest, Go 1.21)",
             lines=[
                 "• data-plane-proxy    : go vet ./... && go build ./... && go test -v -race -count=1 ./...",
                 "• control-plane/ca    : go vet ./... && go build ./... && go test -v -race -count=1 ./...",
                 "• Ephemeral CA + leaf x509 bundles synthesized via t.TempDir() so CI runs 100% self-contained with zero pre-shared keys"
             ], bg_color="#f1f5f9", border_color="#64748b", title_size=10.8, sub_size=9.2)
    save_fig("13_Go_Gateway_Concurrency_and_Internals.png")


# 14: Review 3 Live Demo & AWS Cloud Execution Playbook
def render_14():
    fig, ax = setup_canvas(
        "14: Review 3 Live Demonstration & Cloud VPS Execution Playbook",
        "End-to-End Proof on Local 4-Container Mesh & AWS EC2 Ubuntu Deployment via SSH Tunnel"
    )
    steps = [
        ("STEP 1: Mesh & CI", "make up && make race",
         ["• 4 containers booted:", "  gateway, ca, orders, pay", "• Only :8443 host exposed", "• Dual Go -race suites green"],
         "#e0f2fe", "#0284c7"),
        ("STEP 2: 6-Pillar Proof", "make verify-all",
         ["• 7-test mTLS/PBAC matrix", "• 4-bridge & HMAC -> 401", "• Join token replay -> 401", "• Kill-switch & Learning mode"],
         "#d1fae5", "#059669"),
        ("STEP 3: SOC & PKI UI", "http://127.0.0.1:8444",
         ["• Mint Join Token in modal", "• enroll.py local CSR sign", "• Live Policy Studio hot-push", "• Click hash block -> modal"],
         "#ede9fe", "#7c3aed"),
        ("STEP 4: AWS EC2 Live", "verify_enterprise --skip-docker",
         ["• vps_setup.sh --configure-ufw", "• SSH tunnel :8444 / :8445", "• 25 red-team vectors fired", "• 44+ SHA-256 blocks verified"],
         "#fef3c7", "#d97706"),
    ]
    for i, (t, cmd, bullets, bg, bc) in enumerate(steps):
        x = 3.5 + i * 24
        draw_box(ax, x, 24, 21.5, 54, t, subtitle=cmd, lines=bullets,
                 bg_color=bg, border_color=bc, title_size=10.5, sub_size=8.8)
        if i < 3:
            draw_arrow(ax, x + 21.5, 51, x + 24, 51, "", color="#64748b", lw=2.0)

    ax.text(50, 11, "Fallback & Verification: verifyaudit CLI + Pre-captured V2.3 SOC & PKI screenshots archived in report-images/",
            ha="center", va="center", fontsize=10, fontweight="bold", color="#047857",
            bbox=dict(facecolor="#ecfdf5", edgecolor="#059669", boxstyle="round,pad=0.3"))
    save_fig("14_Live_Demo_Execution_Playbook.png")


if __name__ == "__main__":
    print("Rendering all 14 ZetaShield V2.3 Enterprise (Review 3) presentation diagrams...")
    render_01()
    render_02()
    render_03()
    render_04()
    render_05()
    render_06()
    render_07()
    render_08()
    render_09()
    render_10()
    render_11()
    render_12()
    render_13()
    render_14()
    print("All 14 Review 3 presentation diagrams rendered cleanly!")
