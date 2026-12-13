#!/usr/bin/env python3
"""scripts/render_diagrams.py — ZetaShield V2.3 Enterprise (Review 3)
Generates publication-grade figures (fig_1_1, fig_1_2, fig_2_1, fig_3_1, fig_4_2, fig_4_3, fig_6_1)
inside report-images/final/."""

import os
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT_DIR = os.path.join(REPO_ROOT, "report-images", "final")
os.makedirs(OUT_DIR, exist_ok=True)


def draw_box(ax, x, y, w, h, title, subtitle=None, bg_color="#e2e8f0", border_color="#64748b",
             text_color="#0f172a", title_size=12.5, sub_size=10.2, lw=2.0):
    rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.03",
                                  linewidth=lw, edgecolor=border_color, facecolor=bg_color)
    ax.add_patch(rect)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold", color=text_color)
        ax.text(x + w / 2, y + h * 0.32, subtitle, ha="center", va="center",
                fontsize=sub_size, color=text_color)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold", color=text_color)


def draw_arrow(ax, x1, y1, x2, y2, label=None, color="#2563eb", lw=2.4, label_color="#1e293b",
               style="->", rad=0.0, ls="-", label_size=9.8):
    conn = f"arc3,rad={rad}" if rad != 0 else "arc3"
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle=style, linestyle=ls, color=color, lw=lw, connectionstyle=conn))
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 0.02, label, ha="center", va="bottom", fontsize=label_size,
                fontweight="bold", color=label_color,
                bbox=dict(boxstyle="round,pad=0.18", facecolor="#ffffff", edgecolor="#cbd5e1", lw=1.0, alpha=0.96))


# FIG 1.1: Flat Network vs ZetaShield V2.3 Zero-Trust
def render_fig_1_1():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6.2), dpi=200)
    fig.patch.set_facecolor("#f8fafc")
    for ax in (ax1, ax2):
        ax.set_facecolor("#f8fafc")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

    ax1.text(0.5, 0.94, "Flat Network (Perimeter Trust Model)", ha="center", va="center",
             fontsize=14.5, fontweight="bold", color="#b91c1c")
    ax1.text(0.5, 0.88, "Vulnerable: Hard Outer Firewall, Unauthenticated Internal Mesh",
             ha="center", va="center", fontsize=10.5, color="#64748b")
    b1 = patches.FancyBboxPatch((0.04, 0.06), 0.92, 0.78, boxstyle="round,pad=0.02",
                                lw=2.3, ls="--", edgecolor="#dc2626", facecolor="#fef2f2")
    ax1.add_patch(b1)
    ax1.text(0.5, 0.78, "TRUSTED INTERNAL SUBNET (Zero East-West Checks)",
             ha="center", va="center", fontsize=10.5, fontweight="bold", color="#dc2626")

    draw_box(ax1, 0.08, 0.48, 0.24, 0.16, "Ingress API", "Port 80 / 443", "#fed7aa", "#ea580c")
    draw_box(ax1, 0.38, 0.48, 0.24, 0.16, "Orders API", ":9091 (Open)", "#fed7aa", "#ea580c")
    draw_box(ax1, 0.68, 0.48, 0.24, 0.16, "Payments API", ":9092 (Open)", "#fed7aa", "#ea580c")
    draw_box(ax1, 0.38, 0.12, 0.24, 0.16, "Compromised Pod", "Spoofs Header/IP", "#fca5a5", "#dc2626")

    draw_arrow(ax1, 0.32, 0.56, 0.38, 0.56, "HTTP", color="#ea580c")
    draw_arrow(ax1, 0.62, 0.56, 0.68, 0.56, "HTTP", color="#ea580c")
    draw_arrow(ax1, 0.50, 0.28, 0.50, 0.48, "Lateral Pivot", color="#dc2626", lw=2.8)
    draw_arrow(ax1, 0.62, 0.20, 0.80, 0.48, "Unrestricted Access", color="#dc2626", lw=2.8, rad=-0.2)

    ax2.text(0.5, 0.94, "ZetaShield V2.3 Enterprise Architecture", ha="center", va="center",
             fontsize=14.5, fontweight="bold", color="#047857")
    ax2.text(0.5, 0.88, "Micro-CA SVIDs + Lock-Free PBAC + 4-Bridge Containment + Hop-2 HMAC",
             ha="center", va="center", fontsize=10.5, color="#64748b")
    b2 = patches.FancyBboxPatch((0.04, 0.06), 0.92, 0.78, boxstyle="round,pad=0.02",
                                lw=2.3, ls="--", edgecolor="#059669", facecolor="#ecfdf5")
    ax2.add_patch(b2)
    ax2.text(0.5, 0.78, "MICRO-SEGMENTED WORKLOAD FLEET (Zero Implicit Trust)",
             ha="center", va="center", fontsize=10.5, fontweight="bold", color="#059669")

    draw_box(ax2, 0.08, 0.48, 0.24, 0.16, "Enrolled Client", "24h SPIFFE SVID", "#bae6fd", "#0284c7")
    draw_box(ax2, 0.37, 0.38, 0.26, 0.30, "zeta-gateway\n(:8443 / :8444)", "mTLS + Atomic PBAC\nHMAC + SHA-256 Chain", "#a7f3d0", "#059669", title_size=13)
    draw_box(ax2, 0.68, 0.58, 0.24, 0.16, "orders-api", "orders-net (HMAC)", "#fed7aa", "#ea580c")
    draw_box(ax2, 0.68, 0.32, 0.24, 0.16, "payments-api", "payments-net (HMAC)", "#fed7aa", "#ea580c")
    draw_box(ax2, 0.08, 0.12, 0.24, 0.16, "Rogue / Attacker", "Untrusted / Revoked", "#fca5a5", "#dc2626")

    draw_arrow(ax2, 0.32, 0.56, 0.37, 0.56, "mTLS + SAN", color="#0284c7")
    draw_arrow(ax2, 0.63, 0.58, 0.68, 0.66, "ALLOW + HMAC", color="#059669")
    draw_arrow(ax2, 0.63, 0.48, 0.68, 0.40, "ALLOW + HMAC", color="#059669")
    draw_arrow(ax2, 0.32, 0.20, 0.44, 0.38, "No/Bad Cert", color="#dc2626", lw=2.8)
    ax2.text(0.37, 0.28, "495 TLS_REJECT", color="#dc2626", fontweight="bold", fontsize=9.8,
             bbox=dict(facecolor="#ffffff", edgecolor="#dc2626", boxstyle="round,pad=0.18"))

    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "fig_1_1.png"), dpi=200)
    plt.close()
    print("Saved fig_1_1.png")


# FIG 1.2: 4-Stage Design Evolution Timeline (V0.1 -> V2.3 Enterprise)
def render_fig_1_2():
    fig, ax = plt.subplots(figsize=(14, 5.8), dpi=200)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.2)
    ax.axis("off")

    ax.text(5, 3.85, "ZetaShield Architectural Evolution Timeline (Phase I V0.1 -> Phase II Review 3 V2.3)",
            ha="center", va="center", fontsize=15.5, fontweight="bold", color="#0f172a")
    ax.text(5, 3.45, "Iterative Hardening Informed by Review 1, Review 2, Race-Detector CI & Cloud VPS Engineering",
            ha="center", va="center", fontsize=10.8, color="#64748b")

    ax.plot([1.0, 9.0], [2.15, 2.15], color="#cbd5e1", lw=5, zorder=1)
    milestones = [
        (1.3, "#3b82f6", "V0.1 (Review 1)", "• 4-hop sidecar mesh\n• Header identity\n• >15ms latency", "#eff6ff", "#1e3a8a"),
        (3.75, "#f59e0b", "V1.0 - V2.0 (Rev 2)", "• 2-hop Go proxy (~0.60ms)\n• mTLS + SPIFFE + zeta-net\n• 7-test adversarial suite", "#fffbeb", "#92400e"),
        (6.25, "#8b5cf6", "V2.1 - V2.2 (Track 1-4)", "• 4-bridge + Hop-2 HMAC\n• atomic.Pointer + SOC UI\n• 4,625 RPS + Cloud kit", "#f5f3ff", "#5b21b6"),
        (8.7, "#10b981", "V2.3 (Review 3)", "• Pure-Go zeta-ca (:8445)\n• Join tokens + SAN anti-spoof\n• 6-pillar verify_enterprise", "#ecfdf5", "#065f46"),
    ]
    for x, dot_col, title, sub, bg, tc in milestones:
        ax.plot(x, 2.15, marker="o", markersize=15, color=dot_col, zorder=2)
        draw_box(ax, x - 1.1, 0.25, 2.2, 1.55, title, sub, bg_color=bg, border_color=dot_col,
                 text_color=tc, title_size=11.5, sub_size=9.5)

    draw_box(ax, 3.3, 2.48, 3.4, 0.72, "Review Feedback -> Production Engineering",
             "Eliminated sidecar sprawl, added Micro-CA attestation & SHA-256 ledger",
             bg_color="#fff1f2", border_color="#f43f5e", text_color="#9f1239", title_size=10.5, sub_size=8.8)

    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "fig_1_2.png"), dpi=200)
    plt.close()
    print("Saved fig_1_2.png")


# FIG 2.1: Istio Sidecar Mesh vs ZetaShield V2.3 Dual-Plane Gateway
def render_fig_2_1():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.8), dpi=200)
    fig.patch.set_facecolor("#f8fafc")
    for ax in (ax1, ax2):
        ax.set_facecolor("#f8fafc")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

    ax1.text(0.5, 0.94, "Conventional Kubernetes Service Mesh (4 Hops)",
             ha="center", va="center", fontsize=13.5, fontweight="bold", color="#475569")
    ax1.text(0.5, 0.88, "Requires K8s Control Plane + Envoy Sidecar Per Workload",
             ha="center", va="center", fontsize=10.2, color="#64748b")
    draw_box(ax1, 0.05, 0.45, 0.19, 0.24, "Pod A\n(App)", "Service A", "#e2e8f0", "#64748b", title_size=11.5)
    draw_box(ax1, 0.26, 0.45, 0.20, 0.24, "Sidecar A\n(Envoy)", "50MB+ RAM", "#fee2e2", "#ef4444", title_size=11.5)
    draw_box(ax1, 0.54, 0.45, 0.20, 0.24, "Sidecar B\n(Envoy)", "50MB+ RAM", "#fee2e2", "#ef4444", title_size=11.5)
    draw_box(ax1, 0.76, 0.45, 0.19, 0.24, "Pod B\n(App)", "Service B", "#e2e8f0", "#64748b", title_size=11.5)
    draw_box(ax1, 0.30, 0.10, 0.40, 0.22, "K8s Control Plane (istiod)", "Heavy xDS & Mesh Management", "#f1f5f9", "#94a3b8", title_size=11.5)
    draw_arrow(ax1, 0.24, 0.57, 0.26, 0.57, "1", color="#64748b")
    draw_arrow(ax1, 0.46, 0.57, 0.54, 0.57, "2 (mTLS)", color="#ef4444")
    draw_arrow(ax1, 0.74, 0.57, 0.76, 0.57, "3", color="#64748b")
    draw_arrow(ax1, 0.42, 0.32, 0.36, 0.45, color="#94a3b8", lw=1.6)
    draw_arrow(ax1, 0.58, 0.32, 0.64, 0.45, color="#94a3b8", lw=1.6)

    ax2.text(0.5, 0.94, "ZetaShield V2.3 Dual-Plane Hub (2 Data Hops)",
             ha="center", va="center", fontsize=13.5, fontweight="bold", color="#0284c7")
    ax2.text(0.5, 0.88, "Single Binary Data Plane + Pure-Go Micro-CA (~0.48ms Seq / 4,625 RPS)",
             ha="center", va="center", fontsize=10.2, color="#64748b")
    draw_box(ax2, 0.05, 0.48, 0.23, 0.24, "Workload", "Local Key + CSR\n24h SPIFFE SVID", "#bae6fd", "#0284c7", title_size=11.5)
    draw_box(ax2, 0.35, 0.40, 0.28, 0.38, "zeta-gateway\n(:8443 / :8444)", "mTLS + SAN Extract\natomic.Pointer PBAC\nHop-2 HMAC + Audit", "#d1fae5", "#059669", title_size=12)
    draw_box(ax2, 0.35, 0.10, 0.28, 0.20, "zeta-ca (:8445)", "Isolated CA Key\nSingle-Use Tokens", "#ede9fe", "#7c3aed", title_size=11)
    draw_box(ax2, 0.70, 0.60, 0.25, 0.20, "orders-api (:9091)", "Internal + HMAC", "#fed7aa", "#ea580c", title_size=11.5)
    draw_box(ax2, 0.70, 0.34, 0.25, 0.20, "payments-api (:9092)", "Internal + HMAC", "#fed7aa", "#ea580c", title_size=11.5)

    draw_arrow(ax2, 0.28, 0.60, 0.35, 0.60, "Hop 1: mTLS", color="#0284c7")
    draw_arrow(ax2, 0.16, 0.48, 0.35, 0.20, "CSR Sign", color="#7c3aed")
    draw_arrow(ax2, 0.49, 0.40, 0.49, 0.30, "Revoke Check", color="#7c3aed", style="<->")
    draw_arrow(ax2, 0.63, 0.62, 0.70, 0.70, "Hop 2 HMAC", color="#059669")
    draw_arrow(ax2, 0.63, 0.50, 0.70, 0.44, "Hop 2 HMAC", color="#059669")

    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "fig_2_1.png"), dpi=200)
    plt.close()
    print("Saved fig_2_1.png")


# FIG 3.1: ZetaShield V2.3 System Context Diagram
def render_fig_3_1():
    fig, ax = plt.subplots(figsize=(13.5, 6.8), dpi=200)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    ax.text(5, 5.85, "ZetaShield V2.3 Enterprise System Context Diagram",
            ha="center", va="center", fontsize=15.5, fontweight="bold", color="#0f172a")
    ax.text(5, 5.45, "Data Plane (:8443), Control/SOC (:8444), Micro-CA (:8445), Isolated Bridges & Hash-Chained Ledger",
            ha="center", va="center", fontsize=10.5, color="#64748b")

    draw_box(ax, 0.4, 3.8, 2.3, 1.3, "Authorized Services", "24h SPIFFE SVIDs\n(CA-Signed X.509)", "#eff6ff", "#3b82f6", title_size=12)
    draw_box(ax, 0.4, 1.8, 2.3, 1.3, "Untrusted Adversaries", "No Cert / Self-Signed\nTraversal / Burst DoS", "#fff1f2", "#f43f5e", title_size=12)
    draw_box(ax, 0.4, 0.25, 2.3, 1.1, "Operator / SSH Tunnel", "Cyber-SOC UI (:8444)\nzetashield_ctl + enroll.py", "#fef3c7", "#d97706", title_size=11.5)

    draw_box(ax, 3.4, 1.8, 3.1, 3.3, "ZetaShield V2.3 Gateway\n(:8443 Ingress | :8444 Control)",
             "• GetConfigForClient mTLS + 495 Log\n• Path Guard + Kill-Switch (sync.Map)\n• Lock-Free atomic.Pointer PBAC\n• Token-Bucket Limiter (429)\n• Hop-2 HMAC-SHA256 Signer\n• Policy Studio & SSE Broadcaster",
             "#ecfdf5", "#10b981", title_size=12.5, sub_size=9.5)

    draw_box(ax, 3.4, 0.25, 3.1, 1.15, "zeta-ca Micro-CA (:8445)",
             "Isolated ca-key.pem | Join Token Burn\nCSR Anti-Spoofing | Renewal Guard", "#f3e8ff", "#7c3aed", title_size=11.5)

    draw_box(ax, 7.3, 3.8, 2.3, 1.3, "orders-api (:9091)", "zeta-orders-net\nHMAC Verified", "#fef3c7", "#f59e0b", title_size=12)
    draw_box(ax, 7.3, 1.8, 2.3, 1.3, "payments-api (:9092)", "zeta-payments-net\nHMAC Verified", "#fef3c7", "#f59e0b", title_size=12)
    draw_box(ax, 7.3, 0.25, 2.3, 1.15, "SHA-256 Audit Ledger", "audit.log.jsonl (13 fields)\nverifyaudit Attested", "#e2e8f0", "#64748b", title_size=11.5)

    draw_arrow(ax, 2.7, 4.45, 3.4, 4.2, "mTLS :8443", color="#3b82f6")
    draw_arrow(ax, 2.7, 2.45, 3.4, 2.8, "Blocked (495/403)", color="#f43f5e")
    draw_arrow(ax, 2.7, 0.85, 3.4, 2.2, "Admin Token", color="#d97706")
    draw_arrow(ax, 2.7, 0.65, 3.4, 0.75, "CSR/Token", color="#7c3aed")
    draw_arrow(ax, 4.95, 1.8, 4.95, 1.4, "/api/v1/ca/*", color="#7c3aed", style="<->")
    draw_arrow(ax, 6.5, 4.15, 7.3, 4.45, "HMAC Forward", color="#10b981")
    draw_arrow(ax, 6.5, 2.75, 7.3, 2.45, "HMAC Forward", color="#10b981")
    draw_arrow(ax, 6.5, 2.0, 7.3, 0.9, "Hash Chain", color="#64748b")

    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "fig_3_1.png"), dpi=200)
    plt.close()
    print("Saved fig_3_1.png")


# FIG 4.2: Request Lifecycle & Micro-CA Attestation Sequence Diagram
def render_fig_4_2():
    fig, ax = plt.subplots(figsize=(13.8, 7.6), dpi=200)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")

    ax.text(5, 9.65, "V2.3 Request Lifecycle & Micro-CA Attestation Sequence",
            ha="center", va="center", fontsize=15, fontweight="bold", color="#0f172a")
    ax.text(5, 9.25, "Local CSR Enrollment -> Strict mTLS/PBAC Checkpoints -> Hop-2 HMAC -> SHA-256 Ledger",
            ha="center", va="center", fontsize=10.2, color="#64748b")

    cols = [1.2, 3.6, 6.2, 8.7]
    names = ["Workload\n(enroll.py / SVID)", "Micro-CA\n(zeta-ca :8445)", "ZetaShield GW\n(mTLS + PBAC)", "HMAC Backend /\nSHA-256 Ledger"]
    for c, n in zip(cols, names):
        draw_box(ax, c - 1.0, 8.2, 2.0, 0.8, n, bg_color="#e2e8f0", border_color="#475569", title_size=10)
        ax.plot([c, c], [0.6, 8.2], color="#cbd5e1", ls="--", lw=1.8)

    events = [
        (7.5, 1.2, 3.6, "1. POST /ca/v1/sign (Join Token + Local CSR)", "#7c3aed", "->"),
        (6.8, 3.6, 1.2, "2. Atomic Burn -> Strip Spoofed SANs -> 24h SVID", "#059669", "-->"),
        (6.0, 1.2, 6.2, "3. mTLS Request + SPIFFE URI SAN (:8443)", "#2563eb", "->"),
        (5.2, 6.2, 1.2, "[Drop] Bad Cert -> 495 TLS_REJECT Logged Live", "#dc2626", "-->"),
        (4.4, 6.2, 6.2, "4. Check Traversal + Kill-Switch + atomic.Pointer PBAC + Rate", "#475569", "-"),
        (3.6, 6.2, 1.2, "[Deny] Revoked / No ALLOW Rule -> 403 Forbidden", "#dc2626", "-->"),
        (2.8, 6.2, 8.7, "5. Forward Hop-2 + X-ZetaShield-Signature (HMAC)", "#059669", "->"),
        (2.0, 8.7, 1.2, "6. Backend Verifies HMAC -> Stream 200 OK (or 503)", "#059669", "-->"),
        (1.1, 6.2, 8.7, "7. Non-blocking Hash Chain -> audit.log.jsonl + SSE", "#475569", "->"),
    ]
    for y, x1, x2, label, color, style in events:
        if x1 == x2:
            ax.text(x1 + 0.15, y, label, ha="left", va="center", fontsize=9.0, color=color, fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.22", facecolor="#ffffff", edgecolor="#cbd5e1", lw=1.0))
        else:
            ls = "--" if "--" in style else "-"
            ax.annotate("", xy=(x2, y), xytext=(x1, y),
                        arrowprops=dict(arrowstyle="->", linestyle=ls, color=color, lw=2.1))
            ax.text((x1 + x2) / 2, y + 0.16, label, ha="center", va="bottom",
                    fontsize=9.0, color=color, fontweight="bold")

    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "fig_4_2.png"), dpi=200)
    plt.close()
    print("Saved fig_4_2.png")


# FIG 4.3: 4-Container / 4-Bridge Docker Network Topology
def render_fig_4_3():
    fig, ax = plt.subplots(figsize=(13.5, 6.6), dpi=200)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    ax.text(5, 5.85, "Docker Compose 4-Container / 4-Bridge Network Isolation (V2.3)",
            ha="center", va="center", fontsize=15, fontweight="bold", color="#0f172a")
    host = patches.FancyBboxPatch((0.3, 0.3), 9.4, 5.1, boxstyle="round,pad=0.03",
                                  lw=2.2, edgecolor="#64748b", facecolor="#f1f5f9")
    ax.add_patch(host)
    ax.text(0.6, 5.15, "HOST / CLOUD VPS (UFW + Loopback Control Isolation)",
            fontsize=11, fontweight="bold", color="#475569")

    draw_box(ax, 0.6, 3.3, 2.1, 1.35, "Public Caller\n(mTLS Client)", "Connects :8443\n(Only Public Port)", "#ffffff", "#0284c7", title_size=11)
    draw_box(ax, 0.6, 1.5, 2.1, 1.35, "Operator / Tunnel", "127.0.0.1:8444 (SOC)\n127.0.0.1:8445 (CA)", "#e0e7ff", "#4f46e5", title_size=11)
    draw_box(ax, 0.6, 0.45, 2.1, 0.8, "Bypass :9091/:9092", "Connection Refused", "#fee2e2", "#dc2626", title_size=10.2, sub_size=9)

    mesh = patches.FancyBboxPatch((3.2, 0.5), 6.2, 4.3, boxstyle="round,pad=0.03",
                                  lw=2.2, ls="--", edgecolor="#0284c7", facecolor="#e0f2fe")
    ax.add_patch(mesh)
    ax.text(6.3, 4.55, "4 ISOLATED DOCKER BRIDGE NETWORKS", ha="center",
            fontsize=11, fontweight="bold", color="#0369a1")

    draw_box(ax, 3.5, 2.35, 2.3, 1.85, "zeta-gateway", "zeta-ingress-net (:8443)\nLoopback (:8444)\nBridges all 4 nets", "#dcfce7", "#16a34a", title_size=12)
    draw_box(ax, 3.5, 0.7, 2.3, 1.25, "zeta-ca", "zeta-ca-net (:8445)\nIsolated ca-key.pem", "#ede9fe", "#7c3aed", title_size=11.5)
    draw_box(ax, 6.7, 2.8, 2.4, 1.4, "zeta-orders (:9091)", "zeta-orders-net\ninternal: true | HMAC", "#fed7aa", "#ea580c", title_size=11.5)
    draw_box(ax, 6.7, 0.8, 2.4, 1.4, "zeta-payments (:9092)", "zeta-payments-net\ninternal: true | HMAC", "#fed7aa", "#ea580c", title_size=11.5)

    draw_arrow(ax, 2.7, 3.9, 3.5, 3.5, "mTLS :8443", color="#0284c7")
    draw_arrow(ax, 2.7, 2.2, 3.5, 2.7, ":8444", color="#4f46e5")
    draw_arrow(ax, 2.7, 1.8, 3.5, 1.3, ":8445", color="#7c3aed")
    draw_arrow(ax, 4.65, 2.35, 4.65, 1.95, "ca-net", color="#7c3aed", style="<->")
    draw_arrow(ax, 5.8, 3.4, 6.7, 3.5, "HMAC", color="#16a34a")
    draw_arrow(ax, 5.8, 2.8, 6.7, 1.5, "HMAC", color="#16a34a")

    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "fig_4_3.png"), dpi=200)
    plt.close()
    print("Saved fig_4_3.png")


# FIG 6.1: Enterprise FinTech / Cloud Deployment Scenario (V2.3)
def render_fig_6_1():
    fig, ax = plt.subplots(figsize=(13.5, 6.5), dpi=200)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")

    ax.text(5, 5.65, "Production Deployment Scenario: Cloud VPS / FinTech Microservice Mesh (V2.3)",
            ha="center", va="center", fontsize=14.5, fontweight="bold", color="#0f172a")
    ax.text(5, 5.25, "PCI-DSS Least-Privilege Segmentation, Micro-CA Short-Lived SVIDs & SSH-Tunneled SOC Governance",
            ha="center", va="center", fontsize=10.5, color="#64748b")

    draw_box(ax, 0.4, 2.9, 2.3, 1.6, "Enrolled Workloads\n& Frontend Pods", "24h SVIDs from zeta-ca\nLocal private keys only", "#eff6ff", "#3b82f6", title_size=11.5)
    draw_box(ax, 0.4, 0.8, 2.3, 1.5, "SOC Operator\n(SSH Tunnel)", ":8444 Kill-Switch\nPolicy & PKI Studio", "#fef3c7", "#d97706", title_size=11.5)

    draw_box(ax, 3.5, 1.2, 2.9, 3.5, "ZetaShield V2.3 Mesh\n(Gateway + Micro-CA)",
             "• Enforces Cloud SAN mTLS\n• Lock-Free Atomic PBAC\n• Instant 1-Click Kill-Switch\n• Hop-2 HMAC Backend Auth\n• Tamper-Evident SHA-256 Log",
             "#d1fae5", "#059669", title_size=12.5, sub_size=10)

    draw_box(ax, 7.2, 3.6, 2.4, 1.25, "Orders Bridge", "zeta-orders-net\nMethods: [GET]", "#fef3c7", "#f59e0b", title_size=11.5)
    draw_box(ax, 7.2, 2.1, 2.4, 1.25, "Payments PCI Zone", "zeta-payments-net\nMethods: [GET, POST]", "#fee2e2", "#ef4444", title_size=11.5)
    draw_box(ax, 7.2, 0.6, 2.4, 1.25, "Lateral Jump Probe", "orders -> payments\nDENY (403) + Audit", "#fee2e2", "#dc2626", title_size=11.5)

    draw_arrow(ax, 2.7, 3.7, 3.5, 3.5, "mTLS (:8443)", color="#3b82f6")
    draw_arrow(ax, 2.7, 1.55, 3.5, 1.9, "Admin Tunnel", color="#d97706")
    draw_arrow(ax, 6.4, 3.6, 7.2, 4.2, "ALLOW GET + HMAC", color="#059669")
    draw_arrow(ax, 6.4, 2.8, 7.2, 2.7, "ALLOW POST + HMAC", color="#059669")
    draw_arrow(ax, 6.4, 1.8, 7.2, 1.2, "BLOCK 403", color="#dc2626")

    plt.tight_layout()
    plt.savefig(os.path.join(OUT_DIR, "fig_6_1.png"), dpi=200)
    plt.close()
    print("Saved fig_6_1.png")


if __name__ == "__main__":
    render_fig_1_1()
    render_fig_1_2()
    render_fig_2_1()
    render_fig_3_1()
    render_fig_4_2()
    render_fig_4_3()
    render_fig_6_1()
    print("All V2.3 Enterprise report diagrams rendered cleanly!")
