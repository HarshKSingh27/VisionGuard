from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.inspection import Inspection


def _build_scaled_image(
    image_path: str | None, max_width: float, max_height: float
) -> RLImage | None:
    """Load an image from disk and scale it proportionally to fit within bounds."""
    if not image_path:
        return None
    path = Path(image_path)
    if not path.is_file():
        return None
    try:
        with PILImage.open(path) as img:
            orig_w, orig_h = img.size
        if orig_w <= 0 or orig_h <= 0:
            return None
        scale = min(max_width / orig_w, max_height / orig_h, 1.0)
        return RLImage(str(path), width=orig_w * scale, height=orig_h * scale)
    except Exception:
        return None


def generate_pdf_report(inspection: Inspection) -> BytesIO:
    """Generate a formatted PDF defect inspection report for the given inspection."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        title=f"VisionGuard Inspection Report - {inspection.id}",
        author="VisionGuard Automated Inspection System",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "VisionGuardTitle",
        parent=styles["Heading1"],
        fontSize=17,
        leading=21,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "VisionGuardSubtitle",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#475569"),
        spaceAfter=8,
    )
    section_heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=11.5,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "BodyTextCustom",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#334155"),
    )
    disclaimer_style = ParagraphStyle(
        "DisclaimerStyle",
        parent=styles["Normal"],
        fontSize=7.8,
        leading=10.5,
        textColor=colors.HexColor("#64748B"),
    )

    elements = []

    # Header Banner
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    header_table = Table(
        [
            [
                Paragraph("<b>VisionGuard</b>", ParagraphStyle(
                    "BrandHeader",
                    parent=styles["Normal"],
                    fontSize=15,
                    textColor=colors.white,
                )),
                Paragraph(
                    f"Generated: {generated_at}",
                    ParagraphStyle(
                        "BrandTimestamp",
                        parent=styles["Normal"],
                        fontSize=8.5,
                        alignment=2,
                        textColor=colors.HexColor("#CBD5E1"),
                    ),
                ),
            ]
        ],
        colWidths=[3.75 * inch, 3.4 * inch],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(header_table)
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("Surface Defect Inspection Report", title_style))
    elements.append(
        Paragraph(
            "Automated AI-Assisted Industrial Quality Assurance Summary",
            subtitle_style,
        )
    )

    # Inspection Details Table
    elements.append(Paragraph("Inspection Overview", section_heading_style))
    status_text = (inspection.inspection_status or "unknown").upper()
    inspected_at = (
        inspection.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")
        if inspection.created_at
        else "N/A"
    )
    details_data = [
        ["Field", "Value"],
        ["Inspection ID", str(inspection.id)],
        ["Inspection Status", status_text],
        ["Total Defects Detected", str(inspection.total_defects)],
        ["Confidence Threshold", f"{inspection.confidence_threshold:.2f}"],
        ["Model Version", inspection.model_version or "N/A"],
        ["Inspected At", inspected_at],
        ["Source File", Path(inspection.original_image_path).name],
    ]
    details_table = Table(details_data, colWidths=[2.1 * inch, 5.05 * inch])
    status_color = (
        colors.HexColor("#DC2626")
        if status_text == "DEFECTIVE"
        else colors.HexColor("#16A34A")
    )
    details_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (1, 2), (1, 2), status_color),
                ("FONTNAME", (1, 2), (1, 2), "Helvetica-Bold"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(details_table)
    elements.append(Spacer(1, 8))

    # Optional Annotated Image
    visual_path = inspection.annotated_image_path or inspection.original_image_path
    rl_image = _build_scaled_image(visual_path, max_width=5.2 * inch, max_height=2.3 * inch)
    if rl_image is not None:
        elements.append(
            KeepTogether(
                [
                    Paragraph("Annotated Inspection Visual", section_heading_style),
                    rl_image,
                    Spacer(1, 8),
                ]
            )
        )

    # Detections Table
    detections = sorted(
        list(inspection.detections or []),
        key=lambda d: d.confidence,
        reverse=True,
    )
    defect_heading = Paragraph("Detected Defects", section_heading_style)
    if detections:
        class_counts = Counter(det.class_name for det in detections)
        breakdown = ", ".join(
            f"{cls_name}: {count}" for cls_name, count in class_counts.most_common()
        )
        summary_para = Paragraph(f"<b>Defect Class Summary:</b> {breakdown}", body_style)

        det_rows = [["#", "Defect Class", "Confidence", "Bounding Box (x1, y1, x2, y2)"]]
        for idx, det in enumerate(detections, start=1):
            bbox_str = f"({det.x1:.1f}, {det.y1:.1f}, {det.x2:.1f}, {det.y2:.1f})"
            det_rows.append(
                [
                    str(idx),
                    det.class_name,
                    f"{det.confidence * 100:.1f}%",
                    bbox_str,
                ]
            )

        det_table = Table(
            det_rows,
            colWidths=[0.45 * inch, 2.05 * inch, 1.15 * inch, 3.5 * inch],
            repeatRows=1,
        )
        det_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ALIGN", (0, 0), (0, -1), "CENTER"),
                    ("ALIGN", (2, 0), (2, -1), "RIGHT"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        defect_block = [defect_heading, summary_para, Spacer(1, 5), det_table]
        if len(detections) <= 12:
            elements.append(KeepTogether(defect_block))
        else:
            elements.extend(defect_block)
    else:
        elements.append(
            KeepTogether(
                [
                    defect_heading,
                    Paragraph(
                        "No surface defects exceeded the configured confidence threshold. Surface passed automated visual inspection.",
                        body_style,
                    ),
                ]
            )
        )

    elements.append(Spacer(1, 10))

    # Disclaimer Footer
    disclaimer_box = Table(
        [
            [
                Paragraph(
                    "<b>Disclaimer:</b> This report was generated automatically by VisionGuard AI defect detection software. "
                    "Detection results depend on image lighting, resolution, and configured confidence thresholds. "
                    "Critical manufacturing or safety-sensitive dispositions should be independently verified by qualified quality assurance personnel.",
                    disclaimer_style,
                )
            ]
        ],
        colWidths=[7.15 * inch],
    )
    disclaimer_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(disclaimer_box)

    doc.build(elements)
    buffer.seek(0)
    return buffer
