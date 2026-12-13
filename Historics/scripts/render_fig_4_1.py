#!/usr/bin/env python3
"""scripts/render_fig_4_1.py — ZetaShield V2.3 Enterprise (Review 3)
Renders high-DPI Figure 4.1 (Dual-Plane 2-Hop Gateway + Micro-CA Architecture) into report-images/final/."""

import os
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT_DIR = os.path.join(REPO_ROOT, "report-images", "final")
os.makedirs(OUT_DIR, exist_ok=True)


def draw_box(ax, x, y, w, h, title, subtitle=None, bg_color="#e2e8f0", border_color="#64748b",
             text_color="#0f172a", title_size=12.5, sub_size=10, lw=2.0):
    rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.03",
                                  linewidth=lw, edgecolor=border_color, facecolor=bg_color)
    ax.add_patch(rect)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold", color=text_color)
        ax.text(x + w / 2, y + h * 0.31, subtitle, ha="center", va="center",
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


def main():
    fig, ax = plt.subplots(figsize=(13.5, 6.6), dpi=200)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    ax.text(5, 5.82, "V2.3 Enterprise Consolidated Dual-Plane Architecture",
            ha="center", va="center", fontsize=15.5, fontweight="bold", color="#0f172a")
    ax.text(5, 5.42, "Pure-Go Data Plane Gateway (:8443/:8444) + Isolated Micro-CA (:8445) + 4-Bridge Internal Mesh",
            ha="center", va="center", fontsize=10.5, color="#64748b")

    draw_box(ax, 0.45, 3.7, 2.25, 1.35, "Calling Workloads",
             "frontend / orders / enrolled\n(24h SPIFFE SVID + mTLS)", "#eff6ff", "#3b82f6", title_size=12, sub_size=9.8)
    draw_box(ax, 0.45, 1.7, 2.25, 1.35, "Attacker / Spoof",
             "No Cert / Untrusted CA\n(495 TLS_REJECT)", "#fff1f2", "#f43f5e", title_size=12, sub_size=9.8)

    draw_box(ax, 3.45, 2.15, 3.0, 2.95, "ZetaShield Gateway\n(:8443 mTLS | :8444 Control)",
             "• GetConfigForClient SAN Extractor\n• Lock-Free atomic.Pointer PBAC\n• Path Guard + Token-Bucket Limit\n• Hop-2 HMAC-SHA256 Signer\n• Policy Studio + Kill-Switch",
             "#ecfdf5", "#10b981", title_size=13, sub_size=9.8)

    draw_box(ax, 7.25, 3.7, 2.3, 1.35, "orders-api (:9091)",
             "zeta-orders-net (Internal)\nHop-2 HMAC Required", "#fef3c7", "#f59e0b", title_size=12, sub_size=9.8)
    draw_box(ax, 7.25, 1.7, 2.3, 1.35, "payments-api (:9092)",
             "zeta-payments-net (Internal)\nHop-2 HMAC Required", "#fef3c7", "#f59e0b", title_size=12, sub_size=9.8)

    draw_box(ax, 0.45, 0.2, 2.25, 1.1, "enroll.py / SOC CLI",
             "Local Keygen + CSR Sign", "#e0e7ff", "#4f46e5", title_size=11.5, sub_size=9.5)
    draw_box(ax, 3.45, 0.2, 3.0, 1.1, "zeta-ca Micro-CA (:8445)",
             "Isolated ca-key.pem | Single-Use Tokens\nCSR SAN Anti-Spoof | Renewal Guard", "#f3e8ff", "#7c3aed", title_size=11.5, sub_size=9.5)
    draw_box(ax, 7.25, 0.2, 2.3, 1.1, "SHA-256 Audit Ledger",
             "audit.log.jsonl + verifyaudit", "#e2e8f0", "#64748b", title_size=11.5, sub_size=9.5)

    draw_arrow(ax, 2.7, 4.35, 3.45, 4.15, "Hop 1: mTLS", color="#3b82f6")
    draw_arrow(ax, 2.7, 2.35, 3.45, 2.75, "TLS Drop (495)", color="#f43f5e")
    draw_arrow(ax, 6.45, 4.15, 7.25, 4.35, "Hop 2: HMAC", color="#10b981")
    draw_arrow(ax, 6.45, 2.85, 7.25, 2.35, "Hop 2: HMAC", color="#10b981")
    draw_arrow(ax, 2.7, 0.75, 3.45, 0.75, "CSR + Token", color="#7c3aed")
    draw_arrow(ax, 4.95, 2.15, 4.95, 1.3, "/api/v1/ca/*", color="#7c3aed", style="<->")
    draw_arrow(ax, 6.45, 2.25, 7.25, 0.85, "Append Block", color="#64748b")

    plt.tight_layout()
    out_file = os.path.join(OUT_DIR, "fig_4_1.png")
    plt.savefig(out_file, dpi=200)
    plt.close()
    print(f"Saved {out_file}")


if __name__ == "__main__":
    main()
