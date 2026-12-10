#!/usr/bin/env python3
"""
build_rehearsal_pdf.py — Generates a publication-grade PDF rehearsal manual
for ZetaShield V2.3 Enterprise — Phase II / Review 3 Presentation (ZTMSFP_Prep_File.pdf).
"""
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.pdfgen import canvas

PDF_OUTPUT = "ZTMSFP_Prep_File.pdf"


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_header_footer(num_pages)
            super().showPage()
        super().save()

    def draw_header_footer(self, total_pages):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))

        if self._pageNumber > 1:
            self.drawString(36, 11 * inch - 25, "ZETASHIELD V2.3 ENTERPRISE — CAPSTONE PHASE II (REVIEW 3) REHEARSAL MANUAL")
            self.drawRightString(8.5 * inch - 36, 11 * inch - 25, "GROUP 39 · VIT BHOPAL")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(36, 11 * inch - 28, 8.5 * inch - 36, 11 * inch - 28)

            self.line(36, 32, 8.5 * inch - 36, 32)
            self.drawString(36, 20, "INTERNAL TEAM PREPARATION & VIVA DEFENSE — ZETASHIELD V2.3 ENTERPRISE")
            page_text = f"Page {self._pageNumber} of {total_pages}"
            self.drawRightString(8.5 * inch - 36, 20, page_text)

        self.restoreState()


def create_rehearsal_pdf():
    doc = SimpleDocTemplate(
        PDF_OUTPUT,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()

    c_primary = colors.HexColor("#0F172A")
    c_accent = colors.HexColor("#1D4ED8")
    c_cyan = colors.HexColor("#0284C7")
    c_crimson = colors.HexColor("#DC2626")
    c_emerald = colors.HexColor("#059669")
    c_purple = colors.HexColor("#6D28D9")
    c_bg_light = colors.HexColor("#F8FAFC")
    c_text_dark = colors.HexColor("#1E293B")
    c_border = colors.HexColor("#E2E8F0")

    title_style = ParagraphStyle(
        "DocTitle", parent=styles["Normal"],
        fontName="Helvetica-Bold", fontSize=22, leading=26,
        textColor=c_primary, spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle", parent=styles["Normal"],
        fontName="Helvetica", fontSize=11.5, leading=15.5,
        textColor=c_accent, spaceAfter=12,
    )
    meta_style = ParagraphStyle(
        "DocMeta", parent=styles["Normal"],
        fontName="Helvetica-Oblique", fontSize=8.8, leading=12.5,
        textColor=colors.HexColor("#475569"),
    )
    h1_style = ParagraphStyle(
        "SecH1", parent=styles["Normal"],
        fontName="Helvetica-Bold", fontSize=14.5, leading=18.5,
        textColor=c_primary, spaceBefore=13, spaceAfter=6, keepWithNext=True,
    )
    h2_style = ParagraphStyle(
        "SecH2", parent=styles["Normal"],
        fontName="Helvetica-Bold", fontSize=11, leading=14.5,
        textColor=c_accent, spaceBefore=9, spaceAfter=4, keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "CustomBody", parent=styles["Normal"],
        fontName="Helvetica", fontSize=8.5, leading=11.5,
        textColor=c_text_dark, spaceAfter=5,
    )
    script_speaker = ParagraphStyle(
        "ScriptSpeaker", parent=styles["Normal"],
        fontName="Helvetica-Bold", fontSize=9, leading=12,
        textColor=c_accent, spaceBefore=4, spaceAfter=1, keepWithNext=True,
    )
    script_body = ParagraphStyle(
        "ScriptBody", parent=styles["Normal"],
        fontName="Helvetica", fontSize=8.5, leading=11.5,
        textColor=c_text_dark, spaceAfter=4,
    )
    money_line = ParagraphStyle(
        "MoneyLine", parent=styles["Normal"],
        fontName="Helvetica-BoldOblique", fontSize=8.5, leading=11.5,
        textColor=c_crimson, spaceAfter=5,
    )
    table_hdr = ParagraphStyle(
        "TableHdr", parent=styles["Normal"],
        fontName="Helvetica-Bold", fontSize=8, leading=10,
        textColor=colors.white,
    )
    table_cell = ParagraphStyle(
        "TableCell", parent=styles["Normal"],
        fontName="Helvetica", fontSize=7.5, leading=9.8,
        textColor=c_text_dark,
    )
    table_cell_bold = ParagraphStyle(
        "TableCellBold", parent=styles["Normal"],
        fontName="Helvetica-Bold", fontSize=7.5, leading=9.8,
        textColor=c_primary,
    )
    code_style = ParagraphStyle(
        "CodeSnippet", parent=styles["Normal"],
        fontName="Courier", fontSize=7.4, leading=9.5,
        textColor=colors.HexColor("#0F172A"),
    )
    callout_text = ParagraphStyle(
        "CalloutText", parent=styles["Normal"],
        fontName="Helvetica", fontSize=8, leading=11,
        textColor=c_text_dark,
    )
    q_title = ParagraphStyle(
        "QTitle", parent=styles["Normal"],
        fontName="Helvetica-Bold", fontSize=8.5, leading=11.5,
        textColor=c_primary, spaceBefore=4, keepWithNext=True,
    )
    q_ans = ParagraphStyle(
        "QAns", parent=styles["Normal"],
        fontName="Helvetica", fontSize=8, leading=11,
        textColor=c_text_dark, spaceAfter=4,
    )

    story = []

    # =========================================================================
    # COVER / HEADER BANNER
    # =========================================================================
    story.append(Paragraph("ZetaShield V2.3 Enterprise — The Rehearsal File", title_style))
    story.append(Paragraph(
        "Phase II (Review 3) Master Presentation Script, 6-Beat Live Demo Runbook & Viva Defense Manual",
        subtitle_style,
    ))
    story.append(Paragraph(
        "<b>Track:</b> Capstone Project Phase II · Review 3 &nbsp;|&nbsp; <b>Group:</b> 39 &nbsp;|&nbsp; "
        "<b>Release Tag:</b> <code>v2.3-enterprise</code> &nbsp;|&nbsp; <b>Date:</b> December 2026<br/>"
        "<b>Supervisor:</b> Dr. Sajjad Ahmed &nbsp;|&nbsp; <b>Program Chair:</b> Dr. Ajay Kumar Phulre "
        "(School of Computing Science &amp; Engineering, VIT Bhopal University)<br/>"
        "<b>Team:</b> Polisetti Hari Sri Raj Karthik (23BCY10308 · Lead), Subeer Srivastava (23BCY10143), "
        "Sahil Shankar Thakkar (23BCY10043), Shaivyaa Sharma (23BCY10020), Sameep Upadhyay (23BCY10187)",
        meta_style,
    ))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1.5, color=c_accent, spaceBefore=2, spaceAfter=10))

    summary_html = (
        "<b>DOCUMENT MISSION:</b> This Review 3 rehearsal manual coordinates your 24-minute presentation and 6-minute "
        "live demonstration of <b>ZetaShield V2.3 Enterprise</b>. Since Review 2 (V2.0), the system has evolved into a "
        "full Dual-Plane Zero-Trust platform with a <b>4-Container / 4-Bridge Docker mesh</b>, isolated <b>Pure-Go Micro-CA "
        "(:8445)</b> with single-use Join Tokens &amp; local CSR enrollment, <b>lock-free <code>atomic.Pointer</code></b> policy "
        "swaps, <b>Hop-2 HMAC-SHA256</b> origin authentication, a <b>13-field SHA-256 hash-chained audit ledger</b>, the "
        "<b>Cyber-SOC &amp; Policy Studio (:8444)</b>, <b>4,625.1 RPS</b> concurrent throughput, dual Go <code>-race</code> CI, "
        "and verified live deployment on <b>AWS EC2 Ubuntu</b>. Memorize your slides, respect speaker territory, and drill Beats 1–6."
    )
    summary_table = Table([[Paragraph(summary_html, callout_text)]], colWidths=[540])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EFF6FF")),
        ("BOX", (0, 0), (-1, -1), 1, c_accent),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 10))

    # =========================================================================
    # PART 1: SPEAKER MAP & SLIDE ALLOCATION
    # =========================================================================
    story.append(Paragraph("Part 1: The Speaker Map & 16-Slide Allocation (V2.3 Enterprise)", h1_style))
    story.append(Paragraph(
        "Total delivery is strictly budgeted at <b>24 minutes across 16 slides</b> (including the integrated "
        "<b>6-minute live demonstration</b> at Slide 08), leaving crisp buffer for panel viva. Every teammate "
        "owns clear engineering territory aligned with V2.3 deliverables.",
        body_style,
    ))

    speaker_rows = [
        ("01", "Title & V2.3 Enterprise Mission", "Karthik", "1.0m", "Group 39 roster, v2.3-enterprise thesis: Sub-ms Dual-Plane Zero Trust"),
        ("02", "The Problem: Flat Networks & Review 1–2 Gaps", "Karthik", "1.5m", "Diagram 01: East-West exposure, OWASP A01, static certs vs dynamic Micro-CA"),
        ("03", "System Context & Dual-Plane Boundaries", "Karthik", "1.5m", "Diagram 02: Data Plane (:8443), Loopback Control (:8444), Isolated Micro-CA (:8445)"),
        ("04", "4-Container / 4-Bridge Network Isolation", "Karthik", "1.5m", "Diagram 03: zeta-ingress, zeta-ca, zeta-orders (int), zeta-payments (int)"),
        ("05", "Consolidated 2-Hop Gateway & Hop-2 HMAC", "Sameep", "1.5m", "Diagram 04: mTLS Hop-1 + HMAC-SHA256 Hop-2 + header sanitization"),
        ("06", "Micro-CA, Join Tokens & SPIFFE mTLS", "Sahil", "2.0m", "Diagram 05: zeta-ca (:8445), enroll.py local CSR keygen, replay block, SAN trust"),
        ("07", "Lock-Free PBAC, Path Guard & Hot-Reload", "Subeer", "2.0m", "Diagrams 06 & 07: atomic.Pointer snapshot swaps, Policy Studio & Kill-Switch"),
        ("08", "6-Minute Live Demonstration (Beats 1–6)", "Karthik (Lead)\n+ Subeer/Sameep", "6.0m", "Diagram 14: verify_enterprise.py, SOC Policy Studio, enroll.py, verifyaudit, EC2 proof"),
        ("09", "Request Lifecycle Sequence (8-Stage)", "Subeer", "1.0m", "Diagram 08: End-to-end synchronous mTLS -> PBAC -> Rate Limit -> HMAC -> Ledger"),
        ("10", "6-Pillar Enterprise Verifier & 7-Test Matrix", "Sameep", "1.5m", "Diagram 09: verify_enterprise.py [200, TLS_REJECT, 403, 403, 200, TLS_REJECT, 503]"),
        ("11", "SHA-256 Cryptographic Audit Ledger & SOC", "Shaivyaa", "1.5m", "Diagram 10: 13-field hash chain, SSE stream, forensic modal, /app/verifyaudit"),
        ("12", "Concurrent 4,625 RPS & Sub-ms Latency", "Karthik", "1.0m", "Diagram 11: ~0.478ms seq P50 overhead; 4,625.1 RPS at c=50 (P50=5.65ms)"),
        ("13", "Four-Stage Evolution (V0.1 -> V2.3)", "Shaivyaa", "1.0m", "Diagram 12: Review 1 stub -> V2.0 mesh -> V2.2 SOC/HMAC -> V2.3 Micro-CA & EC2"),
        ("14", "Dual-Module Go Internals & -race CI", "Subeer", "1.0m", "Diagram 13: data-plane-proxy + ca-server pure stdlib, 18+ Test funcs under -race"),
        ("15", "Live AWS EC2 Cloud Deployment & V3.0 Path", "Shaivyaa", "1.0m", "vps_setup.sh, UFW lockdown, SSH tunnel, EC2 verification + HA/KMS V3.0 path"),
        ("16", "Summary, Contributions & Viva Defense", "Karthik + All", "1.0m + Q&A", "Deliverables verified, GitHub Actions green, transition cleanly to viva Q&A"),
    ]

    speaker_data = [[
        Paragraph("Slide", table_hdr),
        Paragraph("Topic & Slide Title", table_hdr),
        Paragraph("Speaker", table_hdr),
        Paragraph("Time", table_hdr),
        Paragraph("Core Theme & Visual Anchor", table_hdr),
    ]]
    for num, title, spk, tm, desc in speaker_rows:
        speaker_data.append([
            Paragraph(f"<b>{num}</b>", table_cell),
            Paragraph(title, table_cell),
            Paragraph(f"<b>{spk.replace(chr(10), '<br/>')}</b>", table_cell_bold),
            Paragraph(tm, table_cell),
            Paragraph(desc, table_cell),
        ])

    speaker_table = Table(speaker_data, colWidths=[28, 138, 72, 42, 260])
    speaker_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), c_primary),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, c_border),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_bg_light]),
    ]))
    story.append(speaker_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Comprehensive V2.3 Team Ownership Matrix", h2_style))
    story.append(Paragraph(
        "Aligned strictly with <code>README.md</code>, Go test suites, Docker topology, and AWS EC2 validation.",
        body_style,
    ))

    contrib_data = [
        [
            Paragraph("Member & ID", table_hdr),
            Paragraph("Technical Domain", table_hdr),
            Paragraph("Verified V2.3 Engineering Deliverables", table_hdr),
            Paragraph("Viva Defense Territory", table_hdr),
        ],
        [
            Paragraph("<b>Karthik P.H.S.R</b><br/>(23BCY10308)<br/><i>Project Lead</i>", table_cell),
            Paragraph("<b>Core Gateway, Networking, Cloud VPS &amp; LoadBench</b>", table_cell),
            Paragraph(
                "• Pure-Go L7 Gateway (<code>main.go</code>, <code>proxy.go</code>) with <code>GetConfigForClient</code> &amp; <code>sharedTransport</code><br/>"
                "• Hop-2 HMAC-SHA256 signer (<code>X-ZetaShield-Signature</code>) &amp; header scrubber<br/>"
                "• 4-Container / 4-Bridge <code>docker-compose.yml</code> &amp; <code>vps_setup.sh</code> AWS EC2 deploy<br/>"
                "• Concurrent load harness (<code>cmd/loadtest</code>: 4,625.1 RPS at c=50, ~0.478ms seq)<br/>"
                "• Live demo &amp; <code>verify_enterprise.py</code> master runner",
                table_cell,
            ),
            Paragraph("2-hop vs 4-hop choice, 4-bridge isolation, AWS EC2 UFW + SSH tunnel, latency &amp; V3.0 HA/SPOF", table_cell),
        ],
        [
            Paragraph("<b>Subeer Srivastava</b><br/>(23BCY10143)<br/><i>Policy Architect</i>", table_cell),
            Paragraph("<b>Lock-Free PBAC Engine, Path Guard, Rate Limit &amp; Control API</b>", table_cell),
            Paragraph(
                "• Immutable snapshot swap engine using <code>sync/atomic.Pointer[GatewaySnapshot]</code> (<code>policy.go</code>)<br/>"
                "• Segment-boundary &amp; traversal-safe PBAC evaluator + per-identity token bucket (<code>ratelimit.go</code>)<br/>"
                "• Control Plane REST API (<code>control.go</code>): Kill-Switch, Learning Mode, Policy Studio push/approve<br/>"
                "• <code>data-plane-proxy/policy_test.go</code> (13 test suites under <code>-race</code>)",
                table_cell,
            ),
            Paragraph("<code>atomic.Pointer</code> vs <code>sync.RWMutex</code>, path traversal mitigation, in-memory revocation vs DB", table_cell),
        ],
        [
            Paragraph("<b>Sahil S. Thakkar</b><br/>(23BCY10043)<br/><i>PKI &amp; Micro-CA Lead</i>", table_cell),
            Paragraph("<b>Isolated Micro-CA, Join Tokens &amp; Local CSR Attestation</b>", table_cell),
            Paragraph(
                "• Isolated <code>zeta-ca</code> Go server (<code>control-plane/ca-server/ca.go</code>, <code>main.go</code>)<br/>"
                "• Atomic burn-before-parse single-use Bootstrap Join Tokens (<code>zs_join_...</code>)<br/>"
                "• Zero-key-transfer <code>control-plane/enroll.py</code> local keygen + CSR proof-of-possession<br/>"
                "• CSR SAN anti-spoofing, revocation-gated renewal &amp; 5 race tests (<code>ca_test.go</code>)",
                table_cell,
            ),
            Paragraph("10-goroutine token replay defense, CSR SAN anti-spoofing, 24h SVID expiry vs KMS", table_cell),
        ],
        [
            Paragraph("<b>Shaivyaa Sharma</b><br/>(23BCY10020)<br/><i>SOC, Ledger &amp; Cloud</i>", table_cell),
            Paragraph("<b>Cyber-SOC Console, SHA-256 Ledger &amp; Evolution</b>", table_cell),
            Paragraph(
                "• Single-file Cyber-SOC Web Console (<code>telemetry-dashboard/index.html</code>) over SSE<br/>"
                "• Interactive Policy Studio, Learning Mode one-click rule promotion &amp; PKI modal<br/>"
                "• 13-field SHA-256 chained logger (<code>audit.go</code>) &amp; <code>cmd/verifyaudit</code> CLI verifier<br/>"
                "• Evolution documentation, EC2 runbook &amp; Review 3 report figures",
                table_cell,
            ),
            Paragraph("Hash-chain math &amp; tampering detection, SSE vs WebSocket, Learning Mode workflow", table_cell),
        ],
        [
            Paragraph("<b>Sameep Upadhyay</b><br/>(23BCY10187)<br/><i>Verification &amp; CI Lead</i>", table_cell),
            Paragraph("<b>6-Pillar Verifier, Red-Team Sim, CLI &amp; GitHub CI</b>", table_cell),
            Paragraph(
                "• Master 6-pillar verifier (<code>scripts/verify_enterprise.py</code>) &amp; <code>redteam_sim.py</code><br/>"
                "• 7-test adversarial harness (<code>mock-apps/client.py</code>) &amp; Hop-2 HMAC backend guards<br/>"
                "• Operator CLI (<code>control-plane/zetashield_ctl.py</code>) &amp; dual <code>-race</code> GitHub Actions CI<br/>"
                "• Standardized V2.3 build automation (<code>Makefile</code>)",
                table_cell,
            ),
            Paragraph("Adversarial test coverage, Hop-2 HMAC backend defense, Go <code>-race</code> CI gates", table_cell),
        ],
    ]

    contrib_table = Table(contrib_data, colWidths=[78, 95, 222, 145])
    contrib_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), c_accent),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, c_border),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_bg_light]),
    ]))
    story.append(contrib_table)
    story.append(PageBreak())

    # =========================================================================
    # PART 2: WORD-FOR-WORD SLIDE SCRIPTS (SLIDES 01–16)
    # =========================================================================
    story.append(Paragraph("Part 2: Word-for-Word Slide Scripts (Slides 01–16)", h1_style))
    story.append(Paragraph(
        "Read these lines as natural spoken talking points. Highlighted <b>MONEY LINES</b> summarize the exact "
        "takeaway evaluators grade on.",
        body_style,
    ))

    def add_slide_script(slide_num, title, speaker, duration, visual_cue, script_paragraphs, m_line):
        block = [
            Table(
                [[Paragraph(
                    f"<font color='#FFFFFF'><b>SLIDE {slide_num}: {title}</b></font>",
                    ParagraphStyle("S", fontName="Helvetica-Bold", fontSize=9.5, textColor=colors.white),
                ),
                  Paragraph(
                    f"<font color='#E2E8F0'><b>{speaker}</b> ({duration})</font>",
                    ParagraphStyle("R", fontName="Helvetica-Bold", fontSize=8.5, alignment=2, textColor=colors.white),
                )]],
                colWidths=[390, 150],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), c_primary),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]),
            ),
            Paragraph(f"<i>Visual / Diagram Cue: {visual_cue}</i>", meta_style),
            Spacer(1, 3),
        ]
        for p in script_paragraphs:
            block.append(Paragraph(p, script_body))
        block.append(Paragraph(f"MONEY LINE: \"{m_line}\"", money_line))
        block.append(Spacer(1, 6))
        story.append(KeepTogether(block))

    add_slide_script(
        "01", "Title & V2.3 Enterprise Mission", "Karthik", "1.0m",
        "Cover Slide: ZetaShield V2.3 Enterprise (Review 3 · Tag v2.3-enterprise)",
        [
            "Good morning Professors and panel members. I am Karthik, leading Group 39 alongside Subeer, Sahil, Shaivyaa, and Sameep. For Review 3, we present <b>ZetaShield V2.3 Enterprise</b>—our zero-dependency Go Zero-Trust Micro-Proxy platform.",
            "In Review 2 we proved sub-millisecond mTLS policy enforcement on a single bridge. For Review 3 we eliminated manual bash OpenSSL issuance, added an isolated <b>Micro-CA (:8445)</b>, split the Docker topology into <b>4 kernel-isolated bridges</b> with <b>Hop-2 HMAC verification</b>, added a tamper-evident <b>SHA-256 ledger</b>, launched an interactive <b>Cyber-SOC &amp; Policy Studio (:8444)</b>, and verified the live stack on <b>AWS EC2</b>."
        ],
        "ZetaShield V2.3 brings NIST SP 800-207 cryptographic identity, micro-segmentation, and tamper-evident auditing to Docker workloads in under half a millisecond—without Kubernetes or Envoy complexity."
    )

    add_slide_script(
        "02", "The Problem: Flat Networks & Review Gaps", "Karthik", "1.5m",
        "Diagram 01 (01_Problem_Flat_Network_vs_Zero_Trust.png)",
        [
            "In conventional microservice deployments, perimeter firewalls stop at ingress. Once inside the Docker or VPC subnet, any compromised service can reach payments or orders freely by trusting unauthenticated internal IPs or spoofable headers like <code>X-User-ID</code>.",
            "Earlier service meshes solve this with heavy C++ sidecars and multi-component control planes. Even our own Review 2 prototype still relied on static OpenSSL scripts copying private keys across hosts and lacked Hop-2 backend proof. V2.3 closes every one of those gaps cleanly."
        ],
        "Zero Trust fails if an attacker bypassing the proxy hits a backend port, or if a compromised host copies a CA private key."
    )

    add_slide_script(
        "03", "System Context & Dual-Plane Threat Boundaries", "Karthik", "1.5m",
        "Diagram 02 (02_System_Context_and_Threat_Boundary.png)",
        [
            "ZetaShield enforces strict separation across three security zones. Zone 0 holds untrusted workloads and adversaries hitting the public mTLS listener on <code>:8443</code>, alongside SSH-tunneled administrators.",
            "Zone 1 separates the <b>Data Plane (:8443)</b>, the loopback-only <b>Control Plane (:8444)</b> authenticated via constant-time <code>X-ZetaShield-Admin-Token</code>, and the physically separate <b>Micro-CA container (:8445)</b>. Only <code>zeta-ca</code> mounts <code>ca-key.pem</code>."
        ],
        "Compromising a workload—or even reading Gateway memory—never exposes the Root CA signing key."
    )

    add_slide_script(
        "04", "4-Container / 4-Bridge Network Isolation", "Karthik", "1.5m",
        "Diagram 03 (03_Network_Topology_and_Docker_Isolation.png)",
        [
            "Answering Review 1 and Review 2 feedback directly, <code>docker-compose.yml</code> enforces 4 separate virtual Ethernet bridges at the Linux kernel level. Only port <code>8443</code> binds publicly.",
            "<code>zeta-orders (:9091)</code> and <code>zeta-payments (:9092)</code> sit on <code>internal: true</code> bridges with zero host ports and zero shared DNS—they cannot even resolve each other. Control ports <code>8444</code> and <code>8445</code> bind exclusively to <code>127.0.0.1</code> for SSH-tunneled access."
        ],
        "East-West lateral movement between orders and payments is impossible at both Layer 3/4 kernel bridging and Layer 7 identity policy."
    )

    add_slide_script(
        "05", "Consolidated 2-Hop Gateway & Hop-2 HMAC", "Sameep", "1.5m",
        "Diagram 04 (04_End_to_End_2Hop_Gateway_Architecture.png)",
        [
            "Why did we consolidate from 4-hop sidecars to a 2-hop gateway? Cutting redundant local IPC and duplicate TLS handshakes halves serialization hops while preserving defense in depth.",
            "In Hop 1, the gateway terminates strict TLS 1.3 mTLS, extracts the cryptographic SPIFFE URI SAN, and checks policy. Before forwarding on Hop 2, <code>proxy.go</code> scrubs all caller-supplied <code>X-ZetaShield-*</code> headers, injects the verified SPIFFE ID, and signs <code>METHOD|PATH|IDENTITY</code> using <code>ZS_HMAC_SECRET</code>. Both backends reject unsigned traffic with 401."
        ],
        "Backends stay lightweight because they verify a single stateless HMAC-SHA256 signature rather than maintaining duplicate PKI trust stores."
    )

    add_slide_script(
        "06", "Micro-CA, Join Tokens & SPIFFE mTLS", "Sahil", "2.0m",
        "Diagram 05 (05_mTLS_Handshake_and_SPIFFE_SAN_Extraction.png)",
        [
            "In V2.3, workloads never receive private keys over scp or shared volumes. Operators mint a single-use 256-bit Join Token (<code>zs_join_...</code>) bound to an identity with a 5-minute expiry. The workload runs <code>enroll.py</code> locally, generates an RSA private key that never leaves disk, and submits a signed PKCS#10 CSR.",
            "Inside <code>ca-server/ca.go</code>, a mutex atomically deletes the token <i>before</i> parsing the CSR—neutralizing 10-goroutine replay races—validates CSR signature proof-of-possession, strips any attacker-requested SANs, and signs a short-lived 24-hour SPIFFE SVID. Even <code>/ca/v1/renew</code> checks the Gateway Kill-Switch first."
        ],
        "Private keys never cross the network, join tokens burn atomically on first read, and CSR SAN spoofing is impossible by construction."
    )

    add_slide_script(
        "07", "Lock-Free PBAC, Path Guard & Hot-Reload", "Subeer", "2.0m",
        "Diagrams 06 & 07 (06_PBAC_Policy_Evaluation_Flowchart.png, 07_Hot_Reload_Engine_State_Machine.png)",
        [
            "On every request, <code>isSafePath</code> inspects both raw and URL-unescaped paths—rejecting <code>..</code> traversal tricks like <code>/orders/../payments/</code>, backslashes, and null bytes with HTTP 400—before <code>checkPolicy</code> checks our <code>sync.Map</code> Kill-Switch, enforces segment-boundary prefixes, and applies per-identity token-bucket limits.",
            "Most importantly, hot-reload via disk watching or Cyber-SOC Policy Studio builds a completely validated <code>GatewaySnapshot</code> off-path and performs a lock-free atomic swap via <code>sync/atomic.Pointer[GatewaySnapshot]</code>. Zero goroutine lock contention on reads, and bad YAML aborts cleanly without dropping live connections."
        ],
        "Policy updates, Learning Mode toggles, and 1-Click Kill-Switch revocations apply live in microseconds with zero dropped traffic."
    )

    add_slide_script(
        "08", "6-Minute Live Demonstration Execution", "Karthik + Team", "6.0m",
        "Diagram 14 (14_Live_Demo_Execution_Playbook.png) -> Switch to Terminal + Chrome SOC UI",
        [
            "We now transition to the live system. We will bring up the 4-container mesh, run the 6-pillar automated verifier (<code>scripts/verify_enterprise.py</code>), enroll a new workload without moving any private key via <code>enroll.py</code>, promote a shadowed route live in Cyber-SOC Policy Studio, trigger a 1-click Kill-Switch block, and verify the SHA-256 ledger."
        ],
        "Every slide claim will now be proven live on Docker Desktop and Chrome Cyber-SOC—backed by AWS EC2 evidence."
    )

    add_slide_script(
        "09", "End-to-End Request Lifecycle (8-Stage)", "Subeer", "1.0m",
        "Diagram 08 (08_Request_Lifecycle_Sequence_Diagram.png)",
        [
            "Tracing a single allowed call shows the entire synchronous pipeline: TLS 1.3 handshake with peer SAN extraction, path normalization and Kill-Switch check, lock-free atomic snapshot PBAC lookup, token-bucket refill, Hop-2 HMAC injection over <code>sharedTransport</code>, backend signature check, and async emission to the SHA-256 audit channel."
        ],
        "Authorization is single-pass, lock-free on the hot path, and guaranteed logged before response completion."
    )

    add_slide_script(
        "10", "6-Pillar Enterprise Verifier & Adversarial Suite", "Sameep", "1.5m",
        "Diagram 09 (09_The_7_Test_Adversarial_Suite_Matrix.png)",
        [
            "Rather than cherry-picking curl commands, V2.3 ships a single-command master verifier—<code>scripts/verify_enterprise.py</code> (or <code>make verify-all</code> on Linux)—that tests all 6 security pillars sequentially.",
            "Pillar 1 executes the 7-test matrix (<code>200, TLS_REJECT, 403, 403, 200, TLS_REJECT, 503</code>). Pillar 2 proves kernel port isolation and Hop-2 unsigned <code>401</code> rejection. Pillars 3–6 prove join-token anti-replay, control auth <code>401</code>, Kill-Switch revocation, Learning Mode capture, and <code>/app/verifyaudit</code> hash-chain math."
        ],
        "One command proves TLS authentication, PBAC, kernel isolation, Micro-CA anti-replay, Kill-Switch, and ledger math."
    )

    add_slide_script(
        "11", "SHA-256 Hash-Chained Audit Ledger & Cyber-SOC", "Shaivyaa", "1.5m",
        "Diagram 10 (10_Forensic_Audit_Log_JSONL_Architecture.png) & SOC Screenshot",
        [
            "Each audit record writes 13 structured fields including microsecond latency, SPIFFE identity, decision (<code>ALLOW</code>, <code>DENY</code>, <code>SHADOW_DENY</code>, <code>RATE_LIMITED</code>, <code>TLS_REJECT</code>), and links <code>prev_hash</code> into <code>SHA-256(...)</code>.",
            "Modifying even one character in a historical line breaks every subsequent <code>entry_hash</code> and triggers immediate detection in <code>verifyaudit</code> and our Cyber-SOC banner. The pure-HTML5 Cyber-SOC Console streams live events over SSE, hosts the Policy Studio, and renders per-block forensic diffs."
        ],
        "Log tampering is mathematically verifiable offline by CLI and surfaced in real time on the SOC console."
    )

    add_slide_script(
        "12", "Concurrent 4,625 RPS & Sub-ms Overhead", "Karthik", "1.0m",
        "Diagram 11 (11_Latency_Overhead_Benchmark_Comparison.png)",
        [
            "Security is pointless if it stalls traffic. Using <code>cmd/loadtest</code> on sequential requests, direct backend baseline measured <code>0.58ms</code> vs ZetaShield mTLS Gateway at <code>~1.06ms</code>—an empirical added overhead of only <b>~0.478ms P50</b>.",
            "Under 50 concurrent workers firing 2,000 requests with <code>sharedTransport</code> pooling and lock-free atomic lookups, ZetaShield sustained <b>4,625.1 RPS</b> (vs 7,518.3 RPS direct) with zero errors and <code>P50 = 5.65ms</code> (direct 3.74ms)."
        ],
        "ZetaShield adds under half a millisecond per sequential call and scales cleanly past 4,600 requests per second under concurrency."
    )

    add_slide_script(
        "13", "Four-Stage Evolution (V0.1 -> V2.3 Enterprise)", "Shaivyaa", "1.0m",
        "Diagram 12 (12_Design_Evolution_V01_to_V23.png)",
        [
            "Across two semesters we iterated deliberately from Review 1 feedback: V0.1 Python/SQLite sidecar stub (&gt;15ms) -> V1.0–V2.0 pure-Go 2-hop gateway (~0.60ms, 19 tests) -> V2.2 atomic snapshots, Hop-2 HMAC, SHA-256 ledger, Cyber-SOC, and cloud bootstrap -> V2.3 isolated Micro-CA, CSR enrollment, and 6-pillar automated proof."
        ],
        "Every architectural shift was driven by measured bottlenecks or Review 1/2 committee critique."
    )

    add_slide_script(
        "14", "Dual-Module Go Internals & -race CI", "Subeer", "1.0m",
        "Diagram 13 (13_Go_Gateway_Concurrency_and_Internals.png)",
        [
            "Both Go modules—<code>data-plane-proxy</code> (with 1 dependency: <code>yaml.v3</code>) and <code>control-plane/ca-server</code> (0 external dependencies)—compile with strict <code>go vet</code> and pass GitHub Actions CI under Go's ThreadSanitizer Race Detector (<code>go test -v -race -count=1 ./...</code>) covering 18 top-level test functions across PBAC, control auth, TLS bundle reload, and CA replay protection."
        ],
        "Zero external bloated dependencies, zero detected race conditions, and automated CI verification on every commit."
    )

    add_slide_script(
        "15", "Live AWS EC2 Cloud Proof & V3.0 Horizon", "Shaivyaa", "1.0m",
        "AWS Terminal Figure (fig_5_8.png) & V2.3 PKI Screenshot",
        [
            "Beyond Docker Desktop, we deployed ZetaShield V2.3 to a live Ubuntu AWS EC2 instance in <code>ap-south-1</code> using <code>deploy/vps_setup.sh --configure-ufw</code>. Only SSH (22) and mTLS ingress (8443) open externally; Control (:8444) and Micro-CA (:8445) traverse an encrypted SSH tunnel.",
            "Running <code>verify_enterprise.py --skip-docker</code> and <code>redteam_sim.py</code> over the public internet produced clean green verification with 44+ verified SHA-256 blocks. Looking toward V3.0 open-source adoption: persisting revocations in SQLite/Raft and KMS-backed Root CA keys are our natural production extensions."
        ],
        "ZetaShield is not localhost-only: it has been verified end-to-end across public AWS EC2 internet links over SSH-tunneled control planes."
    )

    add_slide_script(
        "16", "Conclusion & Transition to Viva Defense", "Karthik", "1.0m",
        "Closing Summary Slide (v2.3-enterprise)",
        [
            "To summarize: ZetaShield V2.3 Enterprise delivers cryptographic SPIFFE identity, isolated Micro-CA onboarding, 4-bridge kernel containment, sub-millisecond lock-free PBAC, Hop-2 HMAC defense, a SHA-256 audit ledger, Cyber-SOC governance, and live AWS EC2 verification. Thank you—we welcome your technical questions."
        ],
        "Sub-millisecond Zero Trust in pure Go—built, tested under -race, benchmarked at 4,625 RPS, and verified on AWS."
    )

    story.append(PageBreak())

    # =========================================================================
    # PART 3: LIVE DEMONSTRATION RUNBOOK (6 BEATS · 6 MINUTES)
    # =========================================================================
    story.append(Paragraph("Part 3: Live Demonstration Runbook (6 Beats · 6 Minutes)", h1_style))
    story.append(Paragraph(
        "Execute smoothly across <b>Terminal 1</b> (Docker/Verifier), <b>Terminal 2</b> (Enrollment/Bench/Logs), and "
        "<b>Browser Tab</b> (<code>http://localhost:8444/</code> Cyber-SOC Console). Keep font size &ge; 15pt.",
        body_style,
    ))

    def add_demo_beat(beat_title, role_tag, duration, commands, narration, fallback):
        cmd_html = "<br/>".join(c.replace("<", "&lt;").replace(">", "&gt;") for c in commands)
        tbl = Table([
            [Paragraph(f"<b>{beat_title}</b>", table_hdr), Paragraph(f"{role_tag} · {duration}", table_hdr)],
            [Paragraph(f"<font face='Courier' size='7.4'>{cmd_html}</font>", callout_text),
             Paragraph(f"<b>Say:</b> {narration}<br/><b>Look for:</b> {fallback}", callout_text)],
        ], colWidths=[290, 250])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), c_emerald),
            ("BACKGROUND", (0, 1), (0, 1), colors.HexColor("#F1F5F9")),
            ("BACKGROUND", (1, 1), (1, 1), colors.white),
            ("BOX", (0, 0), (-1, -1), 0.75, c_emerald),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, c_border),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(KeepTogether([tbl, Spacer(1, 6)]))

    add_demo_beat(
        "BEAT 1: 4-Container Mesh & Zero Host-Port Proof", "Karthik", "1.0m",
        [
            "docker compose up --build -d",
            "docker ps --format \"table {{.Names}}\\t{{.Ports}}\"",
            "curl.exe -sS http://localhost:9091/orders/; if ($LASTEXITCODE -ne 0) { \"BLOCKED: internal-only bridge\" }",
        ],
        "\"Four containers start cleanly: zeta-gateway, zeta-ca, zeta-orders, and zeta-payments. Only 8443 is public; 8444/8445 bind to loopback; and curling orders directly refuses because backends have zero host ports.\"",
        "Only 8443 exposed on 0.0.0.0; curl exits with Connection Refused.",
    )

    add_demo_beat(
        "BEAT 2: 1-Command 6-Pillar Enterprise Verification", "Sameep", "1.2m",
        [
            "python scripts/verify_enterprise.py",
            "# Runs Pillars 1-6 (or `make verify-all` on Linux/macOS)",
        ],
        "\"Instead of cherry-picking tests, our master verifier proves the 7-test mTLS matrix, 4-bridge HMAC guard (401 without proxy), Micro-CA token replay block, Kill-Switch (403 -> 200), Learning Mode discovery, and SHA-256 ledger integrity.\"",
        "ALL 6 ENTERPRISE SECURITY PILLARS VERIFIED.",
    )

    add_demo_beat(
        "BEAT 3: Micro-CA Join Token & Zero-Key Enrollment", "Sahil", "1.0m",
        [
            "python control-plane/zetashield_ctl.py mint-token demo-worker --ttl-hours 24",
            "python control-plane/enroll.py --token zs_join_<PASTE> --ca-url http://127.0.0.1:8445 --out ./certs --name demo-worker",
            "# Re-run same enroll.py command -> HTTP 401 token already consumed!",
        ],
        "\"We mint a single-use token, generate the RSA key locally inside enroll.py—never moving ca-key.pem—receive a 24h SPIFFE SVID, and prove replaying that token immediately returns 401.\"",
        "Issued spiffe://zetashield.local/ns/default/sa/demo-worker on 1st call; 401 on 2nd.",
    )

    add_demo_beat(
        "BEAT 4: Cyber-SOC Policy Studio & 1-Click Kill-Switch", "Subeer + Shaivyaa", "1.2m",
        [
            "# Browser: http://localhost:8444/ -> Paste Admin Token",
            "# Click 'LEARNING MODE' -> observe SHADOW_DENY in SSE feed -> Click 'Approve'",
            "# Click 'KILL-SWITCH (Revoke)' on frontend-service -> click 'RESTORE'",
        ],
        "\"In the Cyber-SOC Policy Studio, Learning Mode captures denied paths non-disruptively and lets us approve rules into atomic memory with zero downtime. Clicking Kill-Switch immediately blocks frontend-service in under 1ms.\"",
        "Dashboard KPI & SSE stream update live; atomic swap log printed in gateway.",
    )

    add_demo_beat(
        "BEAT 5: Red-Team Telemetry & SHA-256 Ledger Audit", "Shaivyaa", "0.8m",
        [
            "python mock-apps/redteam_sim.py --count 20",
            "docker exec zeta-gateway /app/verifyaudit -file /app/logs/audit.log.jsonl",
            "# Click any red/green row in Cyber-SOC -> inspect SHA-256 prev_hash/entry_hash",
        ],
        "\"Firing 20 mixed red-team vectors fills the live ledger and attack counters. Every log row hashes prev_hash into entry_hash, verified cryptographically by verifyaudit inside the container.\"",
        "Ledger Verification PASSED (0 tampered entries; genesis chain intact).",
    )

    add_demo_beat(
        "BEAT 6: 4,625 RPS Benchmark & AWS EC2 Cloud Proof", "Karthik", "0.8m",
        [
            "$env:ZS_DEFAULT_RATE_LIMIT=\"50000\"; $env:ZS_DEFAULT_BURST=\"10000\"; docker compose up -d gateway",
            "cd data-plane-proxy; go run ./cmd/loadtest -n 2000 -c 50; cd ..",
            "# Restore default limit after bench: Remove-Item Env:ZS_DEFAULT_*; docker compose up -d gateway",
            "# Fallback/Cloud Visual: show report-images/zetashield_v23_pki_ledger_167.jpg",
        ],
        "\"Under 50 concurrent goroutines firing 2,000 requests, ZetaShield sustains ~4,600+ RPS at single-digit P50 latency (~0.478ms sequential overhead). On AWS EC2 with UFW + SSH tunnel, all remote pillars also passed with 44+ verified blocks.\"",
        "0 failed requests; clean RPS/P50/P99 latency breakdown printed.",
    )

    story.append(PageBreak())

    # =========================================================================
    # PART 4: HIGH-STAKES VIVA DEFENSE Q&A BANK (20 QUESTIONS)
    # =========================================================================
    story.append(Paragraph("Part 4: High-Stakes Review 3 Viva Defense Q&A Bank (20 Questions)", h1_style))
    story.append(Paragraph(
        "Commit these direct, non-defensive, architecturally accurate answers to memory. "
        "Notice we explicitly acknowledge real engineering trade-offs rather than bluffing.",
        body_style,
    ))

    qas = [
        ("Q1. Why use lock-free atomic.Pointer[GatewaySnapshot] instead of keeping sync.RWMutex? (Subeer)",
         "Under high concurrency (50+ workers), sync.RWMutex causes cache-line bouncing across CPU cores whenever reader reference counts are incremented/decremented. In V2.2/V2.3, policy reloads construct a new immutable GatewaySnapshot (compiled policy + pre-warmed reverse proxies + YAML revocations) off the critical path and perform a single atomic pointer swap. Request goroutines execute one atomic Load() with zero locks."),
        ("Q2. How do you guarantee a bad policy push doesn't break running production traffic? (Subeer)",
         "Both disk hot-reload and Control API pushes (POST /api/v1/policy) serialize behind policyApplyMu, parse YAML strictly, reject invalid methods or malformed URLs, and only perform the atomic swap + write after validation succeeds. Invalid YAML fails with 400 Bad Request and leaves the previous snapshot untouched."),
        ("Q3. How does Hop-2 HMAC-SHA256 work, and why didn't you deploy full mTLS between Gateway and Backends? (Karthik / Sameep)",
         "The gateway strips incoming X-ZetaShield-* headers, injects verified X-ZetaShield-Identity, and computes HMAC-SHA256(ZS_HMAC_SECRET, METHOD|PATH|IDENTITY) into X-ZetaShield-Signature. Backends verify using hmac.compare_digest. This keeps backends tiny without duplicating cert reload loops. Trade-off acknowledged honestly: shared symmetric secret rotation requires coordinated restarts in V2.3—upgrading Hop-2 to short-lived backend mTLS or key-ID rotation is planned for V3.0."),
        ("Q4. What happens if an attacker compromises two containers—say orders tries calling payments directly? (Karthik)",
         "Impossible at Layer 3/4 AND Layer 7: in docker-compose.yml, zeta-orders-net and zeta-payments-net have internal: true on separate Linux bridges. orders-api has no DNS route or TCP bridge to payments-api. Even if bridged, payments-api checks Hop-2 HMAC and policy.yaml denies orders-service -> /payments/ by default."),
        ("Q5. Why build your own Micro-CA (zeta-ca) instead of continuing with Bash OpenSSL scripts? (Sahil)",
         "OpenSSL scripts on an operator laptop violate key isolation—everyone on the team or CI runner needed access to ca-key.pem, and certs lasted 90+ days. zeta-ca isolates ca-key.pem exclusively inside a separate container on 127.0.0.1:8445, issues 24-hour short-lived SVIDs, and uses single-use Join Tokens so private keys never leave enrolling workloads."),
        ("Q6. What prevents an attacker from racing your Join Token endpoint 10 times simultaneously? (Sahil)",
         "ca_test.go explicitly tests this with TestConcurrentTokenReplayAttack (10 parallel goroutines using the same token). handleSign locks the token-store mutex and deletes the token record BEFORE parsing the CSR or running RSA signing. Exactly 1 goroutine wins and gets 200 OK; the other 9 deterministically fail with 401 Unauthorized."),
        ("Q7. What if a malicious client sends a forged URI SAN like sa/payments-service inside its CSR? (Sahil)",
         "Verified by TestCSRSANSpoofingNeutralized: handleSign checks csr.CheckSignature() for private-key proof-of-possession, then discards csr.Subject, csr.URIs, and csr.DNSNames completely. The stamped X.509 URI SAN comes strictly from the server-side Join Token's attested Identity string."),
        ("Q8. What if a workload's SVID was compromised right before it hits /ca/v1/renew? (Sahil)",
         "handleRenew checks local Root CA chaining AND calls the Gateway Control Plane (ZS_GATEWAY_CONTROL_URL/api/v1/status) to inspect revoked_identities. If revoked—or if Gateway status is unreachable (fail-closed)—zeta-ca returns 403 Forbidden."),
        ("Q9. What is the real weakness of your Kill-Switch today? (Karthik / Subeer)",
         "Honest production limitation: dynamicRevoked lives in an in-memory sync.Map. While revoking via Cyber-SOC takes <1ms and updates the running process immediately, restarting the zeta-gateway container clears transient RAM revocations unless appended to policy.yaml's revoked_identities list. Persisting revocations to SQLite/etcd is a top V3.0 task."),
        ("Q10. How does your SHA-256 audit ledger detect tampering if someone owns the host disk? (Shaivyaa)",
         "Every audit entry links the prior line's SHA-256 digest via payload = Index|Timestamp|...|DurationUS|PrevHash. Changing any past field invalidates every subsequent entry_hash, caught immediately by cmd/verifyaudit. If an attacker owns root on the host they could recompute the whole file from genesis unless anchors are streamed off-host—so V3.0 pairs this with external WORM/Syslog shipping."),
        ("Q11. How do you stop path traversal attacks like GET /orders/../payments/pay? (Subeer)",
         "Before PBAC lookup or reverse proxy forwarding, isSafePath in main.go inspects both raw req.URL.Path and its URL-unescaped form, rejecting '..', backslashes, or null bytes immediately (HTTP 400 Bad Request + DENY audit entry) before checkPolicy runs. Also matchPathPrefix enforces segment boundaries so '/orders' never falsely matches '/orders-admin'."),
        ("Q12. What triggers TLS_REJECT (495) vs HTTP 403 vs HTTP 429 vs HTTP 503? (Sameep)",
         "TLS_REJECT happens inside Go's tls.Config handshake (GetConfigForClient / VerifyPeerCertificate) when no cert is presented or the cert chains to an untrusted CA. HTTP 403 comes from L7 PBAC / Kill-Switch denial on an authenticated SAN. HTTP 429 triggers when a service exhausts its TokenBucket. HTTP 503 triggers from ReverseProxy.ErrorHandler when an authorized backend is down (fail-closed)."),
        ("Q13. Why do 8444 and 8445 bind to 127.0.0.1 instead of internal Docker or mTLS? (Karthik)",
         "On our Cloud VPS / local host, binding Control (:8444) and Micro-CA (:8445) strictly to 127.0.0.1 paired with UFW firewall drops ensures zero public internet exposure, while operators access both cleanly over authenticated SSH local port forwarding (ssh -N -L 8444:127.0.0.1:8444 ...), plus constant-time X-ZetaShield-Admin-Token."),
        ("Q14. How did you go from ~0.60ms in V2.0 to ~0.478ms sequential and 4,625 RPS concurrent? (Karthik)",
         "Two engineering optimizations: reusing a global http.Transport (sharedTransport) with MaxIdleConns=256 and persistent HTTP/1.1 keep-alives across Hop-2 backends, and switching policy reads from sync.RWMutex locks to lock-free atomic.Pointer loads plus async non-blocking buffered audit channel (entryChan)."),
        ("Q15. Explain Learning Mode—isn't Shadow Mode unsafe in Zero Trust? (Shaivyaa / Subeer)",
         "Learning Mode (SHADOW_DENY) is strictly an onboarding diagnostic mode toggled explicitly by an authenticated operator—never the startup default. It prevents production outages when onboarding legacy apps by logging missing rules into discoveredRules so the operator can inspect and click 'Approve' before flipping back to strict 'enforce'."),
        ("Q16. Why Server-Sent Events (SSE) for Cyber-SOC instead of WebSockets? (Shaivyaa)",
         "Telemetry flow from Gateway -> Browser is unidirectional server-to-client, while control actions are idempotent REST JSON calls with X-ZetaShield-Admin-Token headers. SSE works natively over standard HTTP/1.1 with automatic EventSource browser reconnects and requires zero external Go WebSocket libraries."),
        ("Q17. Isn't a single zeta-gateway a Single Point of Failure (SPOF)? (Karthik)",
         "Yes—in a single-host Docker Compose topology, one zeta-gateway container is a SPOF for East-West traffic. V2.3 focuses on single-node throughput (4,625 RPS) and fail-closed safety. For multi-node high availability in V3.0, multiple stateless gateway replicas sit behind a Keepalived VIP or L4 AWS NLB reading shared policy/revocation state from Raft/etcd."),
        ("Q18. Can ZetaShield replace Istio or Cilium in enterprise Kubernetes? (All — Honest Answer)",
         "No, and it does not try to. Kubernetes clusters with platform teams should use Cilium/Istio. ZetaShield fills the large real-world gap for Docker Compose deployments, SMBs, edge nodes, and Linux VPS hosts that want SPIFFE mTLS, L7 PBAC, Micro-CA issuance, and tamper-evident audit logs without Kubernetes operational overhead."),
        ("Q19. Why test with go test -v -race -count=1 ./... in CI? (Sameep)",
         "Our gateway uses concurrent goroutines across HTTP requests, file watchers, rate-limiter sync.Maps, audit subscriber fan-outs, and 10-goroutine Micro-CA join-token races. Go's -race flag instruments memory accesses at runtime under ThreadSanitizer so every pull request proves zero data races across both modules."),
        ("Q20. How did you deploy and verify on AWS EC2 without committing secrets? (Shaivyaa / Karthik)",
         "deploy/vps_setup.sh generates fresh random 256-bit hex secrets into .env (0600, gitignored), mints Cloud SAN certificates with the EC2 public IP, configures UFW to allow only 22 and 8443, starts the 4 containers, and lets us run verify_enterprise.py --skip-docker and redteam_sim.py over the live internet + SSH tunnel."),
    ]

    for q, a in qas:
        qa_block = KeepTogether([
            Paragraph(q, q_title),
            Paragraph(f"<b>Answer:</b> {a}", q_ans),
        ])
        story.append(qa_block)

    story.append(PageBreak())

    # =========================================================================
    # PART 5: TEAM DOMAIN BRIEFING
    # =========================================================================
    story.append(Paragraph("Part 5: Domain Territory & Team Briefing", h1_style))
    story.append(Paragraph(
        "Stick strictly to your assigned territory during cross-examination. Never interrupt a teammate—if a question "
        "spans domains, answer your half cleanly and pass: <i>'I'll let Subeer cover the atomic swap internals.'</i>",
        body_style,
    ))

    brief_data = [
        [Paragraph("Team Member", table_hdr), Paragraph("Own This Completely", table_hdr), Paragraph("Pass To Teammate", table_hdr)],
        [Paragraph("<b>Karthik</b><br/>(23BCY10308)", table_cell_bold),
         Paragraph("Go L7 proxy &amp; Hop-2 HMAC, 4-bridge Docker topology, AWS EC2 deployment + UFW/SSH tunnel, 4,625 RPS &amp; 0.478ms benchmarks, SPOF/HA trade-offs.", table_cell),
         Paragraph("Internal YAML parser -> Subeer; Micro-CA CSR math -> Sahil; SOC DOM -> Shaivyaa.", table_cell)],
        [Paragraph("<b>Subeer</b><br/>(23BCY10143)", table_cell_bold),
         Paragraph("atomic.Pointer snapshot swaps, isSafePath &amp; segment boundary matching, token-bucket limiter, Policy Studio push/approve APIs, 13 data-plane tests.", table_cell),
         Paragraph("Micro-CA token store -> Sahil; Red-team sim -> Sameep.", table_cell)],
        [Paragraph("<b>Sahil</b><br/>(23BCY10043)", table_cell_bold),
         Paragraph("zeta-ca (:8445), single-use Join Tokens, burn-before-parse mutex race fix, enroll.py local RSA keygen + CSR SAN anti-spoofing, ca_test.go (5 race tests).", table_cell),
         Paragraph("Gateway HTTP proxy pooling -> Karthik; SSE chart UI -> Shaivyaa.", table_cell)],
        [Paragraph("<b>Shaivyaa</b><br/>(23BCY10020)", table_cell_bold),
         Paragraph("13-field SHA-256 hash chain, verifyaudit CLI, pure-HTML5 Cyber-SOC over SSE, Learning Mode rule promotion, V0.1->V2.3 evolution &amp; EC2 overview.", table_cell),
         Paragraph("Micro-CA crypto -> Sahil; Python verifier script -> Sameep.", table_cell)],
        [Paragraph("<b>Sameep</b><br/>(23BCY10187)", table_cell_bold),
         Paragraph("6-pillar verify_enterprise.py, 7-test matrix, Hop-2 Python backend guard, redteam_sim.py, zetashield_ctl.py, Makefile, dual -race GitHub CI.", table_cell),
         Paragraph("atomic.Pointer -> Subeer; EC2 UFW rules -> Karthik.", table_cell)],
    ]
    brief_table = Table(brief_data, colWidths=[85, 275, 180])
    brief_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), c_purple),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, c_border),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_bg_light]),
    ]))
    story.append(brief_table)
    story.append(Spacer(1, 10))

    # =========================================================================
    # PART 6: PRE-REVIEW 3 REHEARSAL SCHEDULE
    # =========================================================================
    story.append(Paragraph("Part 6: Pre-Review 3 Rehearsal Schedule", h1_style))
    sched_data = [
        [Paragraph("Milestone", table_hdr), Paragraph("Focus & Drill", table_hdr), Paragraph("Exit Gate", table_hdr)],
        [Paragraph("<b>T-3 Days</b><br/>Cold Read", table_cell_bold),
         Paragraph("Every member reads Slides 01–16 aloud once with stopwatch.", table_cell),
         Paragraph("Slides fit under 18m total.", table_cell)],
        [Paragraph("<b>T-2 Days</b><br/>6-Beat Demo", table_cell_bold),
         Paragraph("Run docker compose up, verify_enterprise.py, enroll.py, Policy Studio approve, Kill-Switch, redteam_sim.py, and cmd/loadtest cleanly.", table_cell),
         Paragraph("Zero typos; 6 beats finish &lt; 6m.", table_cell)],
        [Paragraph("<b>T-1 Day</b><br/>Hostile Viva", table_cell_bold),
         Paragraph("Full dress rehearsal + rapid-fire Q1–Q20 ambush including honest V3.0 gaps (sync.Map revocation, single-node SPOF).", table_cell),
         Paragraph("24m deck+demo on target; zero bluffing.", table_cell)],
        [Paragraph("<b>Go-Live</b><br/>Day-Of", table_cell_bold),
         Paragraph("Execute T-30 checklist; pre-warm Docker images; keep report-images/zetashield_*.jpg ready as visual backup.", table_cell),
         Paragraph("Calm, confident Review 3 sweep.", table_cell)],
    ]
    sched_table = Table(sched_data, colWidths=[90, 310, 140])
    sched_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), c_primary),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, c_border),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_bg_light]),
    ]))
    story.append(sched_table)
    story.append(Spacer(1, 10))

    # =========================================================================
    # PART 7: DAY-OF EXECUTION CHECKLIST (T-30 MIN)
    # =========================================================================
    story.append(Paragraph("Part 7: Day-of Execution Checklist (T-Minus 30 Minutes)", h1_style))
    checklist_data = [
        [Paragraph("Phase / Time", table_hdr), Paragraph("Action Item & Security Hygiene", table_hdr), Paragraph("Owner", table_hdr)],
        [Paragraph("<b>T-30 min</b><br/>Docker &amp; Certs", table_cell),
         Paragraph("• Start Docker Desktop (<code>docker info</code>). Pre-build mesh: <code>docker compose up --build -d</code> then <code>docker compose down</code> so layers are cached.<br/>"
                   "• Verify local certs exist (run <code>./certs/issue_cert.sh</code> in Git Bash if expired) and local <code>.env</code> is NOT shared on screen.<br/>"
                   "• Run dual-module unit + race sanity: <code>go test -race -count=1 ./...</code> in <code>data-plane-proxy</code> and <code>control-plane/ca-server</code>.", table_cell),
         Paragraph("Karthik / Sameep", table_cell_bold)],
        [Paragraph("<b>T-20 min</b><br/>Screen Layout", table_cell),
         Paragraph("• Terminal 1: Root repo for <code>docker compose up -d</code>, <code>python scripts/verify_enterprise.py</code>, <code>redteam_sim.py</code>, <code>cmd/loadtest</code>.<br/>"
                   "• Terminal 2: Ready for <code>mint-token</code> + <code>enroll.py</code> &amp; <code>docker exec zeta-gateway /app/verifyaudit -file /app/logs/audit.log.jsonl</code>.<br/>"
                   "• Browser Tab 1: <code>http://localhost:8444/</code> (Cyber-SOC); Tab 2: <code>review-assets/index.html</code> Deck; Tab 3: GitHub CI green.", table_cell),
         Paragraph("Karthik / Shaivyaa", table_cell_bold)],
        [Paragraph("<b>T-10 min</b><br/>Fallbacks", table_cell),
         Paragraph("• Keep high-res fallback screenshots open in an offline viewer: <code>report-images/zetashield_v22_cybersoc_dashboard.jpg</code>, "
                   "<code>zetashield_v22_forensic_modal.jpg</code>, <code>zetashield_v23_pki_ledger_167.jpg</code>, and <code>zetashield_github_ci_green.jpg</code>.<br/>"
                   "• Close messaging apps, enable Focus Assist, verify AC power.", table_cell),
         Paragraph("All Members", table_cell_bold)],
        [Paragraph("<b>T-2 min</b><br/>Core Thesis", table_cell),
         Paragraph("Remember: <i>We built a zero-dependency pure-Go Dual-Plane Zero-Trust platform with an isolated Micro-CA, "
                   "4-bridge kernel isolation, sub-millisecond PBAC, SHA-256 audit proof, 4,625 RPS throughput, and live AWS EC2 verification.</i>", table_cell),
         Paragraph("All Members", table_cell_bold)],
    ]
    checklist_table = Table(checklist_data, colWidths=[90, 360, 90])
    checklist_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), c_accent),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, c_border),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_bg_light]),
    ]))
    story.append(checklist_table)

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"[OK] Successfully built {PDF_OUTPUT}")


if __name__ == "__main__":
    create_rehearsal_pdf()
