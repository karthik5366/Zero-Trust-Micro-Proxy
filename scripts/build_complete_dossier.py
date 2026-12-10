#!/usr/bin/env python3
"""
scripts/build_complete_dossier.py — Master Complete Codebase & Technical Architecture Dossier Generator
for ZetaShield V2.3 Enterprise (Capstone Project Phase II · Review 3).

Outputs:
  - ZetaShield_Complete_Project_Review_Dossier.docx
  - Zero_Trust_Micro_Proxy_Full_Project_Code_and_Specs.docx (synchronized mirror)

Security Policy: Never embeds private keys (certs/*-key.pem, ca-key.pem), CSRs, .env secrets,
or raw production IP addresses. Uses RFC 5737 documentation IP (203.0.113.10) for cloud examples.
"""
import io
import os
import re
import shutil
import time
from PIL import Image
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUTPUT_DOCX = os.path.join(ROOT_DIR, "ZetaShield_Complete_Project_Review_Dossier.docx")
SECONDARY_DOCX = os.path.join(ROOT_DIR, "Zero_Trust_Micro_Proxy_Full_Project_Code_and_Specs.docx")

# Styling Colors
C_NAVY = "0F172A"
C_BLUE = "2563EB"
C_LIGHT_BLUE = "EFF6FF"
C_SLATE = "475569"
C_LIGHT_BG = "F8FAFC"
C_BORDER = "CBD5E1"
C_WHITE = "FFFFFF"
C_CODE_BG = "F1F5F9"
C_GREEN = "16A34A"
C_RED = "DC2626"

XML_INVALID_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_xml_text(text):
    if not text:
        return ""
    return XML_INVALID_RE.sub("", text)


def set_cell_background(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def set_table_borders(table, color="CBD5E1", sz="4", val="single"):
    tblPr = table._tbl.tblPr
    tblBorders = parse_xml(f"""
        <w:tblBorders {nsdecls("w")}>
            <w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>
            <w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>
            <w:left w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>
            <w:right w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>
            <w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>
            <w:insideV w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>
        </w:tblBorders>
    """)
    tblPr.append(tblBorders)


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(20)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(clean_xml_text(text))
    run.bold = True
    run.font.name = "Segoe UI"
    run.font.size = Pt(17)
    run.font.color.rgb = RGBColor(15, 23, 42)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(clean_xml_text(text))
    run.bold = True
    run.font.name = "Segoe UI"
    run.font.size = Pt(13)
    run.font.color.rgb = RGBColor(30, 58, 138)
    return p


def add_h3(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(clean_xml_text(text))
    run.bold = True
    run.font.name = "Segoe UI"
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor(37, 99, 235)
    return p


def add_p(doc, text, bold=False, italic=False, color_rgb=(51, 65, 85)):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    run = p.add_run(clean_xml_text(text))
    run.bold = bold
    run.italic = italic
    run.font.name = "Segoe UI"
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(*color_rgb)
    return p


def add_callout(doc, title, text, icon="ARCHITECTURAL PRINCIPLE", border_color="2563EB", bg_color="EFF6FF"):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    tbl.columns[0].width = Inches(7.0)
    cell = tbl.cell(0, 0)
    set_cell_background(cell, bg_color)

    borders = parse_xml(f"""
        <w:tcBorders {nsdecls("w")}>
            <w:left w:val="single" w:sz="24" w:space="0" w:color="{border_color}"/>
            <w:top w:val="none"/>
            <w:right w:val="none"/>
            <w:bottom w:val="none"/>
        </w:tcBorders>
    """)
    cell._tc.get_or_add_tcPr().append(borders)
    set_cell_margins(cell, top=120, bottom=120, left=180, right=180)

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    r_t = p.add_run(clean_xml_text(f"[{icon}]  {title}\n"))
    r_t.bold = True
    r_t.font.name = "Segoe UI"
    r_t.font.size = Pt(10.5)
    r_t.font.color.rgb = RGBColor(30, 58, 138)

    r_b = p.add_run(clean_xml_text(text))
    r_b.font.name = "Segoe UI"
    r_b.font.size = Pt(9.5)
    r_b.font.color.rgb = RGBColor(51, 65, 85)

    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_table(doc, headers, rows, col_widths=None):
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, color="CBD5E1", sz="4", val="single")

    hdr_cells = tbl.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = ""
        set_cell_background(hdr_cells[i], C_NAVY)
        set_cell_margins(hdr_cells[i], top=100, bottom=100, left=120, right=120)
        p = hdr_cells[i].paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(clean_xml_text(h))
        r.bold = True
        r.font.name = "Segoe UI"
        r.font.size = Pt(9.2)
        r.font.color.rgb = RGBColor(255, 255, 255)

    for r_idx, row_data in enumerate(rows):
        row_cells = tbl.rows[r_idx + 1].cells
        bg_col = C_WHITE if r_idx % 2 == 0 else C_LIGHT_BG
        for c_idx, val in enumerate(row_data):
            row_cells[c_idx].text = ""
            set_cell_background(row_cells[c_idx], bg_col)
            set_cell_margins(row_cells[c_idx], top=75, bottom=75, left=110, right=110)
            p = row_cells[c_idx].paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(clean_xml_text(str(val)))
            r.font.name = "Segoe UI"
            r.font.size = Pt(8.8)
            r.font.color.rgb = RGBColor(15, 23, 42)

    if col_widths:
        for row in tbl.rows:
            for idx, width in enumerate(col_widths):
                row.cells[idx].width = width

    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return tbl


def add_file_header_table(doc, rel_path, purpose, language, size_bytes, lines_count):
    headers = ["Repository Relative Path", "Language / Format", "Lines", "Size"]
    rows = [[rel_path, language, f"{lines_count:,}", f"{size_bytes:,} B"]]
    add_table(doc, headers, rows, [Inches(3.2), Inches(1.6), Inches(1.0), Inches(1.2)])

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    r1 = p.add_run("Architectural Purpose: ")
    r1.bold = True
    r1.font.name = "Segoe UI"
    r1.font.size = Pt(9.5)
    r1.font.color.rgb = RGBColor(30, 58, 138)
    r2 = p.add_run(clean_xml_text(purpose))
    r2.font.name = "Segoe UI"
    r2.font.size = Pt(9.5)
    r2.font.color.rgb = RGBColor(51, 65, 85)


def add_code_block(doc, code_str, chunk_size=75):
    lines = clean_xml_text(code_str).splitlines()
    if not lines:
        lines = ["(Empty file)"]

    num_chunks = (len(lines) + chunk_size - 1) // chunk_size
    for c_i in range(num_chunks):
        chunk_lines = lines[c_i * chunk_size : (c_i + 1) * chunk_size]
        start_line = c_i * chunk_size + 1

        tbl = doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        tbl.columns[0].width = Inches(7.0)
        cell = tbl.cell(0, 0)
        set_cell_background(cell, C_CODE_BG)
        set_table_borders(tbl, color="CBD5E1", sz="4", val="single")
        set_cell_margins(cell, top=80, bottom=80, left=110, right=110)

        for idx, line in enumerate(chunk_lines):
            line_no = start_line + idx
            p = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0

            r_num = p.add_run(f"{line_no:4d}  ")
            r_num.font.name = "Consolas"
            r_num.font.size = Pt(7.8)
            r_num.font.color.rgb = RGBColor(148, 163, 184)

            clean_line = line.replace("\t", "    ")
            r_code = p.add_run(clean_line)
            r_code.font.name = "Consolas"
            r_code.font.size = Pt(7.8)
            r_code.font.color.rgb = RGBColor(15, 23, 42)

        doc.add_paragraph().paragraph_format.space_after = Pt(2)


def read_file_safe(rel_path):
    full_path = os.path.join(ROOT_DIR, rel_path)
    if not os.path.exists(full_path):
        return ""
    try:
        with open(full_path, "r", encoding="utf-8") as f:
            return clean_xml_text(f.read())
    except Exception as e:
        try:
            with open(full_path, "r", encoding="latin-1") as f:
                return clean_xml_text(f.read())
        except Exception:
            return f"(Unable to read text file: {e})"


def get_file_stats(rel_path):
    full_path = os.path.join(ROOT_DIR, rel_path)
    if not os.path.exists(full_path):
        return 0, 0
    size = os.path.getsize(full_path)
    content = read_file_safe(rel_path)
    lines = len(content.splitlines())
    return size, lines


def embed_picture(doc, img_path, caption, width_in=6.2, max_height_in=6.8):
    if os.path.exists(img_path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(4)

        target_w = width_in
        try:
            with Image.open(img_path) as im:
                iw, ih = im.size
                if iw > 0 and ih > 0:
                    projected_h = target_w * (ih / iw)
                    if projected_h > max_height_in:
                        target_w = max_height_in * (iw / ih)
                run = p_img.add_run()
                try:
                    run.add_picture(img_path, width=Inches(target_w))
                except Exception:
                    buf = io.BytesIO()
                    im.convert("RGB").save(buf, format="PNG")
                    buf.seek(0)
                    run.add_picture(buf, width=Inches(target_w))
        except Exception:
            p_img.add_run().add_picture(img_path, width=Inches(target_w))

        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(0)
        p_cap.paragraph_format.space_after = Pt(8)
        r_cap = p_cap.add_run(clean_xml_text(caption))
        r_cap.bold = True
        r_cap.font.name = "Segoe UI"
        r_cap.font.size = Pt(9.0)
        r_cap.font.color.rgb = RGBColor(71, 85, 105)
    else:
        add_p(doc, f"[Missing image asset: {img_path}]", italic=True)


def main():
    print("=" * 72)
    print("ZetaShield V2.3 Enterprise — Building Review 3 Complete Dossier (.docx)")
    print("=" * 72)
    t_start = time.time()

    doc = docx.Document()

    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)
        section.header.is_linked_to_previous = False
        section.footer.is_linked_to_previous = False

        p_ft = section.footer.paragraphs[0]
        p_ft.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_ft = p_ft.add_run("ZetaShield V2.3 Enterprise — Review 3 Complete Code & Architecture Dossier (Group 39)")
        r_ft.font.name = "Segoe UI"
        r_ft.font.size = Pt(8.5)
        r_ft.font.color.rgb = RGBColor(148, 163, 184)

    # =========================================================================
    # COVER PAGE
    # =========================================================================
    print("Adding Cover Page...")
    logo_path = os.path.join(ROOT_DIR, "report-images", "final", "vit_bhopal_logo_user.png")
    if not os.path.exists(logo_path):
        logo_path = os.path.join(ROOT_DIR, "report-images", "final", "vit_bhopal_logo.png")
    if os.path.exists(logo_path):
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_before = Pt(18)
        p_logo.paragraph_format.space_after = Pt(16)
        p_logo.add_run().add_picture(logo_path, width=Inches(3.6))

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(8)
    p_title.paragraph_format.space_after = Pt(6)
    r_t = p_title.add_run("ZETASHIELD V2.3 ENTERPRISE")
    r_t.bold = True
    r_t.font.name = "Segoe UI"
    r_t.font.size = Pt(26)
    r_t.font.color.rgb = RGBColor(15, 23, 42)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(0)
    p_sub.paragraph_format.space_after = Pt(10)
    r_s = p_sub.add_run("Dual-Plane Zero-Trust Micro-Proxy, Isolated Micro-CA & Cyber-SOC Platform")
    r_s.bold = True
    r_s.font.name = "Segoe UI"
    r_s.font.size = Pt(13.5)
    r_s.font.color.rgb = RGBColor(37, 99, 235)

    p_desc = doc.add_paragraph()
    p_desc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_desc.paragraph_format.space_before = Pt(0)
    p_desc.paragraph_format.space_after = Pt(18)
    r_d = p_desc.add_run(
        "Review 3 Complete Technical Dossier, Verbatim Source Code Catalog, Isolated Micro-CA Specs, "
        "4-Bridge Topology, Cryptographic Audit Ledger, Live Screenshots & 14 Presentation Blueprints"
    )
    r_d.italic = True
    r_d.font.name = "Segoe UI"
    r_d.font.size = Pt(10)
    r_d.font.color.rgb = RGBColor(71, 85, 105)

    meta_headers = ["Project Metadata Attribute", "Engineering & Academic Specification"]
    meta_rows = [
        ["Project Name & Release", "ZetaShield V2.3 Enterprise (Git Tag: v2.3-enterprise)"],
        ["Academic Milestone", "Capstone Project Phase II — Review 3"],
        ["Institution & School", "School of Computing Science and Engineering, VIT Bhopal University"],
        ["Capstone Group", "Group 39"],
        ["Faculty Supervisor", "Dr. Sajjad Ahmed (SCSE, VIT Bhopal University)"],
        ["Program Chair", "Dr. Ajay Kumar Phulre (SCSE, VIT Bhopal University)"],
        ["Team Lead & Lead Architect", "Polisetti Hari Sri Raj Karthik (Reg. No: 23BCY10308)"],
        ["Team Members", "Subeer Srivastava (23BCY10143), Sahil Shankar Thakkar (23BCY10043), Shaivyaa Sharma (23BCY10020), Sameep Upadhyay (23BCY10187)"],
        ["Repository Root", r"C:\Users\karth\Downloads\Projects\Zero-Trust-Micro-Proxy"],
        ["Dual Go Modules", "data-plane-proxy (1 ext dep: yaml.v3) & control-plane/ca-server (0 ext deps)"],
        ["Empirical Performance", "~0.478 ms sequential P50 tax (0.58ms direct vs ~1.06ms gateway) | 4,625.1 RPS at c=50 (P50 = 5.65 ms vs 7,518.3 RPS / 3.74 ms direct)"],
        ["Dossier Edition Date", "December 2026 (Sanitized Zero-Secret Review 3 Export)"],
    ]
    add_table(doc, meta_headers, meta_rows, [Inches(2.3), Inches(4.7)])
    doc.add_page_break()

    # =========================================================================
    # PART I: ARCHITECTURAL FOUNDATIONS & MASTER REPO INVENTORY
    # =========================================================================
    print("Writing Part I: Master Architectural Foundations & File Inventory...")
    add_h1(doc, "Part I: Master Architectural Foundations & Zero-Trust Guarantees")
    add_p(
        doc,
        "ZetaShield V2.3 Enterprise is a lightweight, dual-plane Layer-7 Zero-Trust security gateway and automated "
        "Micro-CA mesh crafted in pure Go. It eliminates flat-subnet lateral movement across containerized HTTP "
        "microservices without the multi-gigabyte memory footprint or Envoy/Kubernetes operational burden of traditional service meshes.",
    )
    add_callout(
        doc,
        "Defense-in-Depth Dual-Plane Separation (Review 3 Standard)",
        "1. Public Data Ingress (:8443) terminates strict TLS 1.3 mTLS via GetConfigForClient, extracts SPIFFE SAN URIs, "
        "blocks path traversal, enforces per-identity token buckets, and evaluates deny-by-default PBAC rules over a lock-free "
        "atomic.Pointer[GatewaySnapshot].\n"
        "2. Hop-2 Cryptographic Guard strips untrusted X-ZetaShield-* headers, injects verified X-ZetaShield-Identity, and "
        "signs METHOD|PATH|IDENTITY via HMAC-SHA256 on isolated internal Docker bridges (zeta-orders-net, zeta-payments-net).\n"
        "3. Loopback Control Plane (:8444) & Isolated Micro-CA (:8445) restrict root ca-key.pem solely to zeta-ca, issue 24h SVIDs "
        "via burn-before-parse single-use Join Tokens and local CSR keygen (enroll.py), and log every event to a 13-field SHA-256 hash chain.",
        icon="ZERO-TRUST ARCHITECTURE",
    )

    add_h2(doc, "1.1 Six Enterprise Security Pillars (Verified via scripts/verify_enterprise.py)")
    pillars = [
        ["Pillar 1: 7-Test mTLS & PBAC Matrix", "[200, TLS_REJECT, 403, 403, 200, TLS_REJECT, 503] verified deterministically against mock-apps/client.py."],
        ["Pillar 2: 4-Bridge Isolation + Hop-2 HMAC", "Backends have 0 host ports, reside on separate internal:true bridges, and reject unsigned HTTP calls with 401."],
        ["Pillar 3: Micro-CA & Anti-Replay", "Mint single-use Join Token -> enroll.py local RSA keygen & CSR -> replay token fails 401 -> CSR SAN spoofing blocked."],
        ["Pillar 4: Control Auth & Kill-Switch", "Constant-time X-ZetaShield-Admin-Token enforcement (401 without token) + sub-ms 1-click revoke (403 -> restore 200)."],
        ["Pillar 5: Learning Mode & Live Approve", "Toggle mode=learning -> capture SHADOW_DENY flow safely -> promote rule via Policy Studio -> restore enforce (403 -> 200)."],
        ["Pillar 6: SHA-256 Ledger Integrity", "13-field chained JSONL ledger continuously verified by GET /api/v1/status and /app/verifyaudit CLI."],
    ]
    add_table(doc, ["Security Pillar", "Verified Implementation Proof"], pillars, [Inches(2.4), Inches(4.6)])

    add_h2(doc, "1.2 Master Review 3 File Inventory (Sanitized — Private Keys & .env Excluded)")
    add_p(
        doc,
        "The table below indexes all active source code, configuration, container, cloud deployment, Cyber-SOC UI, "
        "verification script, and documentation files in ZetaShield V2.3 Enterprise. Live private keys (certs/*-key.pem, ca-key.pem), "
        "binary builds, and .env secrets are deliberately omitted to maintain strict cryptographic key hygiene.",
    )

    file_manifest = [
        # Data Plane Proxy
        ("data-plane-proxy/main.go", "Data Plane", "Go 1.21", "TLS 1.3 mTLS listener, path guard, Kill-Switch, rate limit & PBAC pipeline"),
        ("data-plane-proxy/proxy.go", "Data Plane", "Go 1.21", "sharedTransport HTTP/1.1 connection pool, header scrubber & Hop-2 HMAC signer"),
        ("data-plane-proxy/policy.go", "Policy Engine", "Go 1.21", "atomic.Pointer[GatewaySnapshot] swapper, segment-boundary PBAC & file watcher"),
        ("data-plane-proxy/ratelimit.go", "Data Plane", "Go 1.21", "Per-identity L7 & handshake TokenBucket limiters backed by sync.Map"),
        ("data-plane-proxy/audit.go", "Audit Ledger", "Go 1.21", "13-field SHA-256 hash-chained async JSONL logger & SSE broadcaster"),
        ("data-plane-proxy/control.go", "Control Plane", "Go 1.21", "127.0.0.1:8444 REST API, constant-time auth, Policy Studio & CA passthrough"),
        ("data-plane-proxy/policy_test.go", "Go Tests", "Go 1.21", "13 adversarial & race-checked test functions covering PBAC, reload, audit & control"),
        ("data-plane-proxy/cmd/loadtest/main.go", "Benchmark", "Go 1.21", "Sequential & c=50 concurrent stress bench (4,625.1 RPS / ~0.478ms seq tax)"),
        ("data-plane-proxy/cmd/verifyaudit/main.go", "Forensic CLI", "Go 1.21", "Standalone cryptographic SHA-256 hash-chain ledger auditor binary"),
        ("data-plane-proxy/go.mod", "Go Module", "go.mod", "Data plane Go module declaration (single dependency: gopkg.in/yaml.v3)"),
        ("data-plane-proxy/go.sum", "Go Checksum", "go.sum", "Cryptographic checksum lockfile for gopkg.in/yaml.v3"),
        # Control Plane & Micro-CA
        ("control-plane/ca-server/main.go", "Micro-CA", "Go 1.21", "Isolated 127.0.0.1:8445 Micro-CA HTTP bootstrap & graceful shutdown"),
        ("control-plane/ca-server/ca.go", "Micro-CA", "Go 1.21", "Pure stdlib X.509 Micro-CA, atomic Join Tokens, CSR SAN anti-spoofing & renew guard"),
        ("control-plane/ca-server/ca_test.go", "Go Tests", "Go 1.21", "5 adversarial tests incl. 10-goroutine token replay & CSR SAN spoofing under -race"),
        ("control-plane/ca-server/go.mod", "Go Module", "go.mod", "Zero-dependency Go stdlib module for zeta-ca"),
        ("control-plane/enroll.py", "PKI Client", "Python 3", "Local RSA private keygen & CSR network enrollment (private key stays on host)"),
        ("control-plane/zetashield_ctl.py", "Operator CLI", "Python 3", "CLI for status, revoke, mode, discover, policy-push, approve, mint-token & audit"),
        ("control-plane/README.md", "Docs", "Markdown", "Decoupled Control Plane (:8444) & Micro-CA (:8445) API & CLI reference"),
        # Infrastructure, Policies & Cloud Deploy
        ("policy.yaml", "Policy Config", "YAML", "Local host-mode routes & least-privilege SPIFFE PBAC rules"),
        ("deploy/policy.docker.yaml", "Policy Config", "YAML", "4-container Docker Compose routes & least-privilege SPIFFE PBAC rules"),
        ("docker-compose.yml", "Mesh Topology", "YAML", "4-container / 4-bridge isolation (ingress, ca, orders internal, payments internal)"),
        ("Dockerfile.gateway", "Container", "Dockerfile", "Multi-stage Go build producing zeta-gateway + verifyaudit binary"),
        ("Dockerfile.ca", "Container", "Dockerfile", "Multi-stage Go build producing zero-dependency zeta-ca Micro-CA container"),
        ("Dockerfile.backend", "Container", "Dockerfile", "Alpine Python container for isolated orders-api & payments-api backends"),
        (".env.example", "Config Template", "Env", "Sanitized cluster secret template (ZS_HMAC_SECRET, ZS_ADMIN_TOKEN, rate limits)"),
        ("Makefile", "Automation", "Make", "Standardized targets: certs, vet, build, test, race, up, verify-all, bench"),
        ("deploy/vps_setup.sh", "Cloud Deploy", "Bash", "Automated Cloud VPS bootstrap (random .env, Cloud SAN cert, UFW lockdown, launch)"),
        ("deploy/CLOUD_DEPLOY.md", "Cloud Runbook", "Markdown", "AWS EC2 / VPS firewall, SSH tunnel (:8444/:8445) & remote verification guide"),
        ("deploy/logs/.gitkeep", "Repo State", "Text", "Preserves empty deploy/logs directory in Git"),
        # Workloads & Verification
        ("mock-apps/client.py", "Adversarial", "Python 3", "7-test mTLS, PBAC, forgery & fail-closed automated test runner"),
        ("mock-apps/orders_api.py", "Backend", "Python 3", "Orders domain API (:9091) verifying Hop-2 X-ZetaShield-Signature HMAC"),
        ("mock-apps/payments_api.py", "Backend", "Python 3", "Payments domain API (:9092) verifying Hop-2 X-ZetaShield-Signature HMAC"),
        ("mock-apps/redteam_sim.py", "Telemetry", "Python 3", "Continuous red-team & mixed traffic stress simulator (local & HTTPS EC2)"),
        ("scripts/verify_enterprise.py", "Master Proof", "Python 3", "6-pillar single-command enterprise verifier (local Docker & --skip-docker cloud)"),
        # PKI Scripts (Safe Governance Only)
        ("certs/generate_ca.sh", "PKI Script", "Bash", "Bootstrap script generating 4096-bit local Root CA pair"),
        ("certs/issue_cert.sh", "PKI Script", "Bash", "SAN-aware workload/gateway X.509 cert script (supports ZS_EXTRA_SANS)"),
        ("certs/README.md", "Docs", "Markdown", "PKI directory architecture & V2.3 Micro-CA migration notes"),
        # Cyber-SOC Console
        ("telemetry-dashboard/index.html", "Cyber-SOC UI", "HTML/JS/CSS", "Real-time SSE SOC console, Policy Studio, PKI modal & SHA-256 forensic modal"),
        ("telemetry-dashboard/README.md", "Docs", "Markdown", "Cyber-SOC observability console & Policy Studio technical documentation"),
        # CI/CD, Governance & Asset Scripts
        (".github/workflows/ci.yml", "CI/CD", "GitHub Actions", "Dual-module go vet, go build & go test -race pipeline"),
        ("LICENSE", "Governance", "Text", "MIT License"),
        (".gitignore", "Git Config", "Text", "Excludes secrets (.env), keys (certs/*.pem), binaries, logs & Old Backup/"),
        ("README.md", "Docs", "Markdown", "Main V2.3 Enterprise technical README & quickstart"),
        ("Development_Plans.txt", "Roadmap", "Text", "V0.1 -> V2.3 milestone record & V3.0 open-source backlog"),
        ("build_rehearsal_pdf.py", "Rehearsal", "Python 3", "Generates ZTMSFP_Prep_File.pdf (Review 3 script, 6-beat demo & 20 Q&As)"),
        ("review-assets/REVIEW_EXPLANATION_GUIDE.md", "Presentation", "Markdown", "Review 3 14-diagram viva presenter scripts & tough panel answers"),
        ("scripts/generate_review_assets.py", "Assets", "Python 3", "Programmatic Matplotlib generator for 14 Review 3 presentation PNGs"),
        ("scripts/render_fig_4_1.py", "Assets", "Python 3", "High-DPI renderer for V2.3 consolidated dual-plane fig_4_1.png"),
        ("scripts/render_diagrams.py", "Assets", "Python 3", "High-DPI renderer for V2.3 academic report figures fig_1_1..fig_6_1"),
        ("scripts/render_figures.py", "Assets", "Python 3", "High-DPI PIL terminal simulation generator for fig_5_1..fig_5_8"),
    ]

    inv_rows = []
    for rel_path, cat, lang, purpose in file_manifest:
        sz, lines = get_file_stats(rel_path)
        inv_rows.append([rel_path, cat, lang, f"{lines:,}", f"{sz:,}", purpose])

    add_table(
        doc,
        ["Relative Path", "Category", "Format", "Lines", "Bytes", "Architectural Role"],
        inv_rows,
        [Inches(1.85), Inches(0.85), Inches(0.75), Inches(0.5), Inches(0.6), Inches(2.45)],
    )
    doc.add_page_break()

    def render_file_section(title, rel_path, purpose, language, deep_dive="", callout=None, chunk_size=75):
        print(f"  -> Embedding {rel_path}...")
        add_h2(doc, title)
        code_str = read_file_safe(rel_path)
        sz, lines = get_file_stats(rel_path)
        add_file_header_table(doc, rel_path, purpose, language, sz, lines)
        if deep_dive:
            add_h3(doc, "Architectural Analysis")
            add_p(doc, deep_dive)
        if callout:
            add_callout(doc, callout[0], callout[1], icon=callout[2])
        add_h3(doc, f"Complete Verbatim Source: {rel_path}")
        add_code_block(doc, code_str, chunk_size=chunk_size)

    # =========================================================================
    # PART II: DATA PLANE GATEWAY & TEST SUITE (PURE GO)
    # =========================================================================
    print("Writing Part II: Data Plane Gateway & Adversarial Go Tests...")
    add_h1(doc, "Part II: Data Plane Gateway & Audit Engine (data-plane-proxy/)")
    render_file_section(
        "2.1 Core Gateway Entrypoint (data-plane-proxy/main.go)",
        "data-plane-proxy/main.go",
        "Terminates TLS 1.3 mTLS via GetConfigForClient, defends against traversal paths, enforces Kill-Switch + token-bucket rate limits + PBAC, and dispatches Hop-2 traffic.",
        "Go 1.21",
        "Zero third-party web frameworks are used. Handshakes verify client chains strictly against the active Root CA pool while concurrent Control Plane API (:8444) and hot-reload watchers execute independently.",
    )
    render_file_section(
        "2.2 Reverse Proxy & Hop-2 HMAC Guard (data-plane-proxy/proxy.go)",
        "data-plane-proxy/proxy.go",
        "Maintains pre-warmed sharedTransport pools (256 idle conns), scrubs forged incoming X-ZetaShield-* headers, and signs X-ZetaShield-Signature with ZS_HMAC_SECRET.",
        "Go 1.21",
    )
    render_file_section(
        "2.3 Lock-Free PBAC & Atomic Snapshot Engine (data-plane-proxy/policy.go)",
        "data-plane-proxy/policy.go",
        "Implements lock-free atomic.Pointer[GatewaySnapshot] swaps, segment-boundary prefix checks, Kill-Switch sync.Map state, Learning Mode discovery, and Control API atomic persistence.",
        "Go 1.21",
    )
    render_file_section(
        "2.4 Per-Identity Token Bucket Rate Limiter (data-plane-proxy/ratelimit.go)",
        "data-plane-proxy/ratelimit.go",
        "Provides mutex-guarded TokenBucket enforcement keyed by verified SPIFFE ID and client IP to defeat flood DoS vectors.",
        "Go 1.21",
    )
    render_file_section(
        "2.5 Cryptographic SHA-256 Audit Ledger & SSE Fan-out (data-plane-proxy/audit.go)",
        "data-plane-proxy/audit.go",
        "Non-blocking buffered channel writing 13-field chained JSONL blocks and broadcasting real-time events to Cyber-SOC subscribers.",
        "Go 1.21",
    )
    render_file_section(
        "2.6 Control Plane & CA Passthrough Server (data-plane-proxy/control.go)",
        "data-plane-proxy/control.go",
        "Loopback REST engine exposing status, SSE events, Kill-Switch revoke/unrevoke, mode toggles, Policy Studio push/approve, audit verify, and Micro-CA passthrough.",
        "Go 1.21",
    )
    render_file_section(
        "2.7 Data Plane Adversarial & Race Test Suite (data-plane-proxy/policy_test.go)",
        "data-plane-proxy/policy_test.go",
        "13 comprehensive Go tests covering PBAC, path traversal, segment boundaries, Kill-Switch, rate limiter, SHA-256 tampering detection, control auth, atomic TLS reload, Policy Studio, and CA passthrough.",
        "Go 1.21 (testing)",
    )
    render_file_section(
        "2.8 Concurrent & Sequential Latency Harness (data-plane-proxy/cmd/loadtest/main.go)",
        "data-plane-proxy/cmd/loadtest/main.go",
        "Measures sequential mTLS enforcement tax (~0.478ms P50) and concurrent goroutine RPS throughput (4,625.1 RPS at c=50).",
        "Go 1.21",
    )
    render_file_section(
        "2.9 Standalone Cryptographic Ledger Verifier (data-plane-proxy/cmd/verifyaudit/main.go)",
        "data-plane-proxy/cmd/verifyaudit/main.go",
        "Offline/container CLI tool validating GenesisHash continuity and recomputing every SHA-256 entry_hash across audit.log.jsonl.",
        "Go 1.21",
    )
    render_file_section(
        "2.10 Go Module Manifest (data-plane-proxy/go.mod)",
        "data-plane-proxy/go.mod",
        "Pins Go version and single YAML parser dependency.",
        "Go Module",
    )
    doc.add_page_break()

    # =========================================================================
    # PART III: CONTROL PLANE & ISOLATED MICRO-CA SERVER
    # =========================================================================
    print("Writing Part III: Control Plane & Isolated Micro-CA...")
    add_h1(doc, "Part III: Isolated Micro-CA & Control Plane Governance (control-plane/)")
    render_file_section(
        "3.1 Micro-CA Server Entrypoint (control-plane/ca-server/main.go)",
        "control-plane/ca-server/main.go",
        "Mounts Root CA key strictly inside zeta-ca and serves loopback /ca/v1/* endpoints on :8445.",
        "Go 1.21 (stdlib only)",
    )
    render_file_section(
        "3.2 Pure-Go Micro-CA & Anti-Replay Engine (control-plane/ca-server/ca.go)",
        "control-plane/ca-server/ca.go",
        "Handles atomic burn-before-parse single-use Join Tokens, CSR signature proof-of-possession, SAN anti-spoofing, 24h SPIFFE SVID issuance, and Gateway revocation-gated renewal.",
        "Go 1.21 (stdlib only)",
    )
    render_file_section(
        "3.3 Adversarial Micro-CA Race Test Suite (control-plane/ca-server/ca_test.go)",
        "control-plane/ca-server/ca_test.go",
        "Tests valid enrollment, 10-goroutine concurrent join-token replay defense (1 win / 9 x 401), CSR SAN spoofing neutralization, expiry/unauth checks, and revocation-blocked renewal.",
        "Go 1.21 (testing)",
    )
    render_file_section(
        "3.4 Micro-CA Go Module (control-plane/ca-server/go.mod)",
        "control-plane/ca-server/go.mod",
        "Confirms zero external third-party dependencies for the Root CA signer.",
        "Go Module",
    )
    render_file_section(
        "3.5 Zero-Key-Transfer Enrollment Client (control-plane/enroll.py)",
        "control-plane/enroll.py",
        "Generates RSA-2048 private key strictly locally via OpenSSL/Python, builds PKCS#10 CSR, exchanges Join Token for 24h SVID, and refuses overwriting existing keys unless requested.",
        "Python 3",
    )
    render_file_section(
        "3.6 Operator Governance CLI (control-plane/zetashield_ctl.py)",
        "control-plane/zetashield_ctl.py",
        "Zero-dependency CLI exposing status, revoke/unrevoke, mode toggle, discovery, Policy Studio push/approve, mint-token, issued-certs, cert rotation, and audit verification.",
        "Python 3",
    )
    render_file_section(
        "3.7 Control Plane & Micro-CA Architecture Guide (control-plane/README.md)",
        "control-plane/README.md",
        "Full operator guide documenting ports :8444/:8445, enrollment flow, CLI table, and ca_test.go coverage.",
        "Markdown",
    )
    doc.add_page_break()

    # =========================================================================
    # PART IV: POLICIES, 4-BRIDGE CONTAINER MESH & CLOUD DEPLOYMENT
    # =========================================================================
    print("Writing Part IV: Policies, 4-Bridge Mesh & AWS Cloud Bootstrap...")
    add_h1(doc, "Part IV: Policies, 4-Bridge Docker Mesh & Cloud Deployment")
    render_file_section("4.1 Local Host Policy (policy.yaml)", "policy.yaml", "Local routes and least-privilege rules.", "YAML")
    render_file_section("4.2 Docker Mesh Policy (deploy/policy.docker.yaml)", "deploy/policy.docker.yaml", "Container DNS routes (orders:9091, payments:9092, intentional dead port 9099 for Test 7) and PBAC rules.", "YAML")
    render_file_section("4.3 4-Container / 4-Bridge Topology (docker-compose.yml)", "docker-compose.yml", "Defines zeta-gateway, zeta-ca, zeta-orders, zeta-payments and 4 isolated bridges (internal:true backends, loopback 8444/8445, no-new-privileges).", "Docker Compose")
    render_file_section("4.4 Gateway Container Build (Dockerfile.gateway)", "Dockerfile.gateway", "Multi-stage Alpine Go build packaging data-plane-proxy and verifyaudit.", "Dockerfile")
    render_file_section("4.5 Micro-CA Container Build (Dockerfile.ca)", "Dockerfile.ca", "Multi-stage Alpine Go build packaging isolated ca-server.", "Dockerfile")
    render_file_section("4.6 Backend Service Container Build (Dockerfile.backend)", "Dockerfile.backend", "Alpine Python container for orders-api and payments-api.", "Dockerfile")
    render_file_section("4.7 Sanitized Secret Template (.env.example)", ".env.example", "Template environment variables (ZS_HMAC_SECRET, ZS_ADMIN_TOKEN, rate limits) keeping real secrets out of Git.", "Env Template")
    render_file_section("4.8 Standardized Project Makefile (Makefile)", "Makefile", "Single-command workflows: make certs, vet, build, test, race, up, verify-all, bench, redteam.", "Makefile")
    render_file_section("4.9 Automated Cloud VPS Bootstrap (deploy/vps_setup.sh)", "deploy/vps_setup.sh", "Generates randomized 256-bit hex secrets into .env (0600), builds Cloud SAN cert, applies UFW firewall lockdown, launches 4 containers, and checks zeta-ca health.", "Bash")
    render_file_section("4.10 Cloud Deployment Runbook (deploy/CLOUD_DEPLOY.md)", "deploy/CLOUD_DEPLOY.md", "Step-by-step AWS EC2 / VPS security group, SSH tunnel (:8444/:8445), remote enrollment & verification manual.", "Markdown")
    doc.add_page_break()

    # =========================================================================
    # PART V: PROTECTED BACKENDS & ADVERSARIAL SUITES
    # =========================================================================
    print("Writing Part V: Backends & Adversarial Verification Harnesses...")
    add_h1(doc, "Part V: Protected Workloads & Adversarial Harnesses (mock-apps/ & scripts/)")
    render_file_section("5.1 7-Test Adversarial Suite (mock-apps/client.py)", "mock-apps/client.py", "Runs 7 sequential security checks validating mTLS, PBAC, lateral block, forged CA rejection, and fail-closed 503.", "Python 3")
    render_file_section("5.2 Orders Domain Service (mock-apps/orders_api.py)", "mock-apps/orders_api.py", "Protected backend verifying Hop-2 HMAC-SHA256 X-ZetaShield-Signature before answering /orders/*.", "Python 3")
    render_file_section("5.3 Payments Domain Service (mock-apps/payments_api.py)", "mock-apps/payments_api.py", "Protected financial backend verifying Hop-2 HMAC-SHA256 X-ZetaShield-Signature before answering /payments/*.", "Python 3")
    render_file_section("5.4 Continuous Red-Team Simulator (mock-apps/redteam_sim.py)", "mock-apps/redteam_sim.py", "Fires randomized legitimate + hostile traffic vectors (including live HTTPS Cloud endpoints) to stress Cyber-SOC telemetry & SHA-256 ledger.", "Python 3")
    render_file_section("5.5 6-Pillar Master Enterprise Verifier (scripts/verify_enterprise.py)", "scripts/verify_enterprise.py", "End-to-end automated verifier proving all 6 enterprise security pillars locally and remotely (--skip-docker).", "Python 3")
    doc.add_page_break()

    # =========================================================================
    # PART VI: PKI SCRIPTS & CRYPTOGRAPHIC KEY HYGIENE
    # =========================================================================
    print("Writing Part VI: Safe PKI Governance & Provisioning Scripts...")
    add_h1(doc, "Part VI: PKI Provisioning Scripts & Key Isolation (certs/)")
    add_callout(
        doc,
        "Cryptographic Key Hygiene Notice",
        "Private key files (certs/ca-key.pem, certs/*-key.pem) and Certificate Signing Requests are excluded from this document "
        "by design. Only non-sensitive provisioning scripts and V2.3 Micro-CA documentation are reproduced below.",
        icon="SECURITY HYGIENE",
        border_color="16A34A",
        bg_color="F0FDF4",
    )
    render_file_section("6.1 Root CA Generation Script (certs/generate_ca.sh)", "certs/generate_ca.sh", "Creates local 4096-bit RSA Root CA keypair and self-signed ca.pem (valid 3650d).", "Bash")
    render_file_section("6.2 SAN-Aware Certificate Issuer (certs/issue_cert.sh)", "certs/issue_cert.sh", "Issues baseline SPIFFE URI SAN certs and Gateway Cloud SAN certs via ZS_EXTRA_SANS.", "Bash")
    render_file_section("6.3 PKI Directory Guide (certs/README.md)", "certs/README.md", "Explains baseline bootstrap vs V2.3 zeta-ca zero-key-transfer enrollment.", "Markdown")
    doc.add_page_break()

    # =========================================================================
    # PART VII: CYBER-SOC WEB CONSOLE
    # =========================================================================
    print("Writing Part VII: Cyber-SOC Web Console...")
    add_h1(doc, "Part VII: Real-Time Cyber-SOC Web Console (telemetry-dashboard/)")
    render_file_section("7.1 Cyber-SOC Console Documentation (telemetry-dashboard/README.md)", "telemetry-dashboard/README.md", "Documents KPI cards, live SSE stream, Policy Studio, PKI & Attestation modal, and SHA-256 diff viewer.", "Markdown")
    render_file_section("7.2 Single-File HTML5/JS Cyber-SOC UI (telemetry-dashboard/index.html)", "telemetry-dashboard/index.html", "Complete dependency-free Web UI driving SSE telemetry, Kill-Switch, Policy Studio live edits, and Micro-CA token minting.", "HTML5 / JS / CSS", chunk_size=70)
    doc.add_page_break()

    # =========================================================================
    # PART VIII: CI/CD, REPOSITORY DOCS & REHEARSAL TOOLING
    # =========================================================================
    print("Writing Part VIII: CI/CD Pipeline & Documentation...")
    add_h1(doc, "Part VIII: CI/CD Pipeline, Repository Docs & Review Generators")
    render_file_section("8.1 Dual-Module Race CI Pipeline (.github/workflows/ci.yml)", ".github/workflows/ci.yml", "Runs go vet, go build, and go test -v -race across both data-plane-proxy and control-plane/ca-server on every push.", "GitHub Actions")
    render_file_section("8.2 Exclusion & Hygiene Rules (.gitignore)", ".gitignore", "Blocks live .env secrets, certs/*.pem private keys, binaries, logs, and Old Backup/ from version control.", "Git Config")
    render_file_section("8.3 Software License (LICENSE)", "LICENSE", "MIT Open Source License.", "Text")
    render_file_section("8.4 Primary Technical README (README.md)", "README.md", "Official GitHub manual, architecture diagrams, 6-pillar verifier table, AWS EC2 & benchmark summary.", "Markdown")
    render_file_section("8.5 Project Evolution & Backlog (Development_Plans.txt)", "Development_Plans.txt", "V0.1 -> V2.3 achieved milestone log and V3.0 open-source roadmap.", "Text")
    render_file_section("8.6 Review 3 Speaking Guide (review-assets/REVIEW_EXPLANATION_GUIDE.md)", "review-assets/REVIEW_EXPLANATION_GUIDE.md", "Slide-by-slide viva explanations and tough examiner answers for all 14 diagrams.", "Markdown")
    doc.add_page_break()

    # =========================================================================
    # PART IX: ALL 14 REVIEW 3 ARCHITECTURE DIAGRAMS (EMBEDDED)
    # =========================================================================
    print("Writing Part IX: Visual Architectural Blueprints (14 Review 3 Diagrams)...")
    add_h1(doc, "Part IX: Review 3 Architectural Diagrams (review-assets/)")
    add_p(doc, "All 14 diagrams below were regenerated cleanly for ZetaShield V2.3 Enterprise (Review 3) and power review-assets/index.html.")

    diagrams = [
        ("01_Problem_Flat_Network_vs_Zero_Trust.png", "Diagram 01: Flat Perimeter Network vs. V2.3 Dual-Plane Zero Trust",
         "Contrasts flat subnet lateral compromise against mTLS SPIFFE identity, Hop-2 HMAC, and isolated bridges."),
        ("02_System_Context_and_Threat_Boundary.png", "Diagram 02: System Context & Dual-Plane Threat Boundaries",
         "Separates untrusted Zone 0 ingress (:8443), Loopback Control (:8444), Isolated Micro-CA (:8445), and Zone 2 internal bridges."),
        ("03_Network_Topology_and_Docker_Isolation.png", "Diagram 03: 4-Container / 4-Bridge Kernel Network Isolation",
         "Proves only :8443 exposes to 0.0.0.0; backends bind strictly to internal:true networks without shared DNS."),
        ("04_End_to_End_2Hop_Gateway_Architecture.png", "Diagram 04: Consolidated 2-Hop Gateway & Hop-2 HMAC Signing",
         "Hop-1 mTLS termination + Hop-2 header scrubbing and HMAC-SHA256 backend authentication."),
        ("05_mTLS_Handshake_and_SPIFFE_SAN_Extraction.png", "Diagram 05: Micro-CA Enrollment, Single-Use Join Tokens & SPIFFE mTLS",
         "Shows local CSR keygen (enroll.py), burn-before-parse join token protection, SAN anti-spoofing, and TLS 1.3 handshake."),
        ("06_PBAC_Policy_Evaluation_Flowchart.png", "Diagram 06: Path Guard, Kill-Switch, Token-Bucket & PBAC Pipeline",
         "Traces isSafePath traversal guard, sync.Map Kill-Switch, segment boundary check, and Learning Mode SHADOW_DENY."),
        ("07_Hot_Reload_Engine_State_Machine.png", "Diagram 07: Lock-Free atomic.Pointer Swap & Policy Studio Hot-Reload",
         "Illustrates off-path snapshot construction and lock-free pointer swaps via both disk watch and Control API."),
        ("08_Request_Lifecycle_Sequence_Diagram.png", "Diagram 08: Chronological 8-Stage Request Sequence",
         "Maps end-to-end synchronous verification and non-blocking buffered SHA-256 ledger emission."),
        ("09_The_7_Test_Adversarial_Suite_Matrix.png", "Diagram 09: 6-Pillar Master Verifier & 7-Test Matrix (Local vs AWS EC2)",
         "Summarizes all 6 verified pillars and CI Go -race matrix across local Docker Desktop and live AWS EC2."),
        ("10_Forensic_Audit_Log_JSONL_Architecture.png", "Diagram 10: 13-Field SHA-256 Cryptographic Audit Ledger & Cyber-SOC",
         "Shows chained PrevHash -> EntryHash verification verified by /app/verifyaudit and live SSE modal inspection."),
        ("11_Latency_Overhead_Benchmark_Comparison.png", "Diagram 11: Sequential (~0.478ms) & Concurrent (4,625.1 RPS) Benchmarks",
         "Presents cmd/loadtest results across sequential P50/P99 latency and 50-worker concurrent stress tests."),
        ("12_Design_Evolution_V01_to_V23.png", "Diagram 12: Engineering Evolution Timeline (V0.1 -> V2.3 Enterprise)",
         "Tracks deliberate evolution from Review 1 sidecar stub through V2.0 mesh to V2.3 Micro-CA and AWS EC2 proof."),
        ("13_Go_Gateway_Concurrency_and_Internals.png", "Diagram 13: Dual-Module Pure-Go Concurrency & Race-Checked Internals",
         "Details goroutine lifecycle, atomic.Pointer, sync.Map limiters, and ThreadSanitizer (-race) CI gates."),
        ("14_Live_Demo_Execution_Playbook.png", "Diagram 14: Review 3 Live Demonstration & Cloud Execution Playbook",
         "Maps the 4-stage live demonstration workflow across local mesh, 6-pillar verifier, SOC UI, and AWS EC2."),
    ]
    for fname, dtitle, ddesc in diagrams:
        add_h2(doc, dtitle)
        embed_picture(doc, os.path.join(ROOT_DIR, "review-assets", fname), f"Figure: {dtitle}", width_in=6.2)
        add_p(doc, ddesc)
    doc.add_page_break()

    # =========================================================================
    # PART X: REAL V2.2 / V2.3 LIVE EVIDENCE SCREENSHOTS
    # =========================================================================
    print("Writing Part X: Real V2.2 / V2.3 Live System Screenshots...")
    add_h1(doc, "Part X: Live System Evidence Gallery (report-images/)")
    add_p(
        doc,
        "Unlike synthetic terminal captures alone, the screenshots below record actual executions of ZetaShield V2.2/V2.3 Enterprise across GitHub Actions CI, Cyber-SOC Web Console, Policy Studio, PKI ledger telemetry, and Red-Team stress runs.",
    )
    live_shots = [
        ("zetashield_v23_pki_ledger_167.jpg", "Live Capture 10.1: V2.3 Micro-CA PKI & 167-Block SHA-256 Ledger State",
         "Captures V2.3 Cyber-SOC header KPIs, PKI & Attestation studio state, and an unbroken 167-block SHA-256 hash chain."),
        ("zetashield_v22_cybersoc_dashboard.jpg", "Live Capture 10.2: Real-Time Cyber-SOC Console & Interactive Policy Studio",
         "Shows SSE live telemetry stream, Kill-Switch toggle controls, Learning Mode discovery queue, and route inspection."),
        ("zetashield_v22_forensic_modal.jpg", "Live Capture 10.3: Per-Block SHA-256 Cryptographic Forensic Inspector Modal",
         "Displays decoded JSONL audit fields including prev_hash, entry_hash, SPIFFE SAN identity, latency, and decision rationale."),
        ("zetashield_v22_redteam_simulator.jpg", "Live Capture 10.4: Mixed-Vector Red-Team Simulator Live Attack Stream",
         "Shows live automated redteam_sim.py traffic distinguishing legitimate ALLOW flows from blocked DENY and TLS_REJECT attempts."),
        ("zetashield_github_ci_green.jpg", "Live Capture 10.5: Dual-Module GitHub Actions CI (-race) Passing Run",
         "Confirms green CI status across data-plane-proxy and control-plane/ca-server with go vet, go build, and go test -race."),
    ]
    for sfile, stitle, sdesc in live_shots:
        add_h2(doc, stitle)
        embed_picture(doc, os.path.join(ROOT_DIR, "report-images", sfile), sdesc, width_in=6.3)
    doc.add_page_break()

    # =========================================================================
    # PART XI: V2.3 REPORT VISUAL CATALOG (ALL 16 FIGURES)
    # =========================================================================
    print("Writing Part XI: V2.3 Report Visual Catalog...")
    add_h1(doc, "Part XI: Complete V2.3 Academic Figure Catalog (report-images/final/)")
    add_p(doc, "All 16 high-resolution report figures in report-images/final/ have been regenerated cleanly for ZetaShield V2.3 Enterprise:")
    report_figures = [
        ["Figure 1.1", "fig_1_1.png", "Flat Perimeter Network vs. ZetaShield V2.3 Dual-Plane Mesh"],
        ["Figure 1.2", "fig_1_2.png", "V2.3 System Context & Zone 0/1/2 Threat Boundaries"],
        ["Figure 2.1", "fig_2_1.png", "4-Container / 4-Bridge Internal Docker Network Isolation"],
        ["Figure 3.1", "fig_3_1.png", "Lock-Free atomic.Pointer Snapshot & Policy Studio State Machine"],
        ["Figure 4.1", "fig_4_1.png", "V2.3 Enterprise Consolidated Dual-Plane Gateway + Micro-CA Architecture"],
        ["Figure 4.2", "fig_4_2.png", "Micro-CA Join Token Enrollment & SPIFFE SAN Extraction"],
        ["Figure 4.3", "fig_4_3.png", "Path Guard, Kill-Switch, Token-Bucket & PBAC Pipeline"],
        ["Figure 5.1", "fig_5_1.png", "Terminal Proof: OpenSSL Decoded 24h SVID with Server-Attested SAN"],
        ["Figure 5.2", "fig_5_2.png", "Terminal Proof: 6-Pillar Master Verifier (verify_enterprise.py)"],
        ["Figure 5.3", "fig_5_3.png", "Terminal Proof: 4,625.1 RPS Concurrent & ~0.478ms Sequential Loadbench"],
        ["Figure 5.4", "fig_5_4.png", "Terminal Proof: Internal-Only Port & Unsigned Hop-2 401 Block"],
        ["Figure 5.5", "fig_5_5.png", "Terminal Proof: Dual-Module Go Race Detector Test Suites"],
        ["Figure 5.6", "fig_5_6.png", "Terminal Proof: Atomic Policy Studio Push, Learning Mode & Kill-Switch"],
        ["Figure 5.7", "fig_5_7.png", "Terminal Proof: 13-Field SHA-256 Ledger & verifyaudit Chain Verification"],
        ["Figure 5.8", "fig_5_8.png", "Terminal Proof: AWS EC2 Ubuntu Deployment & SSH-Tunneled Remote Proof"],
        ["Figure 6.1", "fig_6_1.png", "Engineering Evolution Timeline (V0.1 -> V2.3 Enterprise)"],
    ]
    add_table(doc, ["Figure #", "Asset Filename", "V2.3 Technical Content"], report_figures, [Inches(1.1), Inches(1.5), Inches(4.4)])
    embed_picture(doc, os.path.join(ROOT_DIR, "report-images", "final", "fig_4_1.png"), "Key Figure 4.1: V2.3 Enterprise Consolidated Dual-Plane Architecture", width_in=6.2)
    embed_picture(doc, os.path.join(ROOT_DIR, "report-images", "final", "fig_5_8.png"), "Key Figure 5.8: AWS EC2 Cloud VPS Deployment & SSH-Tunneled Verification (Sanitized RFC 5737 IP)", width_in=6.2)
    doc.add_page_break()

    # =========================================================================
    # PART XII: REVIEW 3 VERIFICATION PLAYBOOK & AUDITOR CHECKLIST
    # =========================================================================
    print("Writing Part XII: Review 3 Verification Playbook...")
    add_h1(doc, "Part XII: Review 3 Verification Playbook & Evaluation Matrix")
    play_steps = [
        ["Step 1: Go Vet, Build & -race Suite", "make vet && make build && make race -> Both data-plane-proxy and control-plane/ca-server compile cleanly with 0 detected data races."],
        ["Step 2: Boot 4-Container / 4-Bridge Mesh", "make up -> Starts zeta-gateway, zeta-ca, zeta-orders, zeta-payments. Only :8443 exposes to 0.0.0.0; :8444 & :8445 bind to 127.0.0.1."],
        ["Step 3: Run 6-Pillar Enterprise Verifier", "make verify-all -> Verifies 7-test matrix, bridge isolation, Hop-2 HMAC, join-token replay block (401), Kill-Switch, Learning Mode, and verifyaudit."],
        ["Step 4: Live SOC UI, Enrollment & Bench", "Open http://localhost:8444/ for Policy Studio & PKI modal, enroll workload via control-plane/enroll.py, run make redteam & make bench."],
    ]
    add_table(doc, ["Verification Step", "Commands & Verified Expected Result"], play_steps, [Inches(2.3), Inches(4.7)])

    audit_rows = [
        ["Cryptographic Identity", "Unforgeable X.509 SPIFFE URI SAN; 24h SVIDs from isolated zeta-ca.", "PASS"],
        ["Micro-CA Anti-Replay", "Mutex-locked burn-before-parse single-use Join Tokens; 10-goroutine test.", "PASS"],
        ["Transport & Kernel Isolation", "tls.RequireAndVerifyClientCert + 4 internal Docker bridges + Hop-2 HMAC.", "PASS"],
        ["PBAC & Lock-Free Reload", "atomic.Pointer[GatewaySnapshot] + isSafePath guard + Policy Studio API.", "PASS"],
        ["Forensic Non-Repudiation", "13-field SHA-256 chained audit.log.jsonl verified by cmd/verifyaudit.", "PASS"],
        ["Performance & Concurrency", "~0.478ms seq P50 overhead; 4,625.1 RPS at c=50 with 0 failed calls.", "PASS"],
        ["Cloud & Key Hygiene", "Sanitized repo (.gitignore), UFW + SSH-tunneled AWS EC2 validation.", "PASS"],
    ]
    add_table(doc, ["Review 3 Audit Dimension", "ZetaShield V2.3 Architectural Proof", "Status"], audit_rows, [Inches(2.0), Inches(4.2), Inches(0.8)])

    add_callout(
        doc,
        "Review 3 Complete Technical Dossier Ready",
        "This dossier encapsulates the complete ZetaShield V2.3 Enterprise (v2.3-enterprise) source code, isolated Micro-CA architecture, "
        "4-bridge Docker topology, SHA-256 audit engine, Cyber-SOC console, 14 Review 3 blueprints, 5 live evidence screenshots, "
        "and sanitized verification playbooks without exposing private keys or secrets.",
        icon="DOSSIER VERIFIED",
        border_color="16A34A",
        bg_color="F0FDF4",
    )

    print(f"Saving Review 3 dossier to: {OUTPUT_DOCX}...")
    doc.save(OUTPUT_DOCX)
    shutil.copy2(OUTPUT_DOCX, SECONDARY_DOCX)
    elapsed = time.time() - t_start
    print(f"[OK] Built {OUTPUT_DOCX} ({os.path.getsize(OUTPUT_DOCX):,} bytes) in {elapsed:.2f}s")
    print(f"[OK] Synced {SECONDARY_DOCX} ({os.path.getsize(SECONDARY_DOCX):,} bytes)")


if __name__ == "__main__":
    main()
