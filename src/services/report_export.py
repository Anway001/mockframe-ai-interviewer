from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.enums import TA_CENTER


def export_markdown(candidate_name, target_role, report):
    c = report["category_breakdown"]
    lines = [
        f"# AI Mock Interview Report",
        f"**Candidate:** {candidate_name}",
        f"**Target Role:** {target_role}",
        f"**Overall Score:** {report['overall_score']} / 100",
        "",
        "## Category Breakdown",
        f"- Technical / Role Knowledge: {c['technical_role_knowledge']} / 100",
        f"- Communication & Clarity: {c['communication_clarity']} / 100",
        f"- Relevance & Resume Alignment: {c['relevance_resume_alignment']} / 100",
        f"- Confidence / Problem-Solving: {c['confidence_problem_solving']} / 100",
        "",
        "## Top Strengths",
        *[f"- {item}" for item in report["strengths"]],
        "",
        "## Areas for Improvement",
        *[f"- {item}" for item in report["improvements"]],
        "",
        "## Question-by-Question Review",
    ]
    for item in report["question_reviews"]:
        lines.extend([
            f"### {item['question']}",
            f"**Your answer:** {item['answer']}",
            f"**Score:** {item['score']} / 100",
            f"**Feedback:** {item['feedback']}",
            f"**Suggested answer:** {item['suggested_answer']}",
            "",
        ])
    return "\n".join(lines)


def export_pdf(candidate_name, target_role, report):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    title = styles["Title"]
    title.alignment = TA_CENTER
    story = [
        Paragraph("AI Mock Interview Report", title),
        Spacer(1, 12),
        Paragraph(f"<b>Candidate:</b> {candidate_name}", styles["Normal"]),
        Paragraph(f"<b>Target Role:</b> {target_role}", styles["Normal"]),
        Paragraph(f"<b>Overall Score:</b> {report['overall_score']} / 100", styles["Heading2"]),
        Paragraph("Category Breakdown", styles["Heading2"]),
    ]
    c = report["category_breakdown"]
    for label, key in [
        ("Technical / Role Knowledge", "technical_role_knowledge"),
        ("Communication & Clarity", "communication_clarity"),
        ("Relevance & Resume Alignment", "relevance_resume_alignment"),
        ("Confidence / Problem-Solving", "confidence_problem_solving"),
    ]:
        story.append(Paragraph(f"{label}: {c[key]} / 100", styles["Normal"]))

    story.append(Paragraph("Top Strengths", styles["Heading2"]))
    story += [Paragraph(item, styles["Normal"]) for item in report["strengths"]]
    story.append(Paragraph("Areas for Improvement", styles["Heading2"]))
    story += [Paragraph(item, styles["Normal"]) for item in report["improvements"]]
    story.append(Paragraph("Question-by-Question Review", styles["Heading2"]))

    for item in report["question_reviews"]:
        story.append(Paragraph(item["question"], styles["Heading3"]))
        story.append(Paragraph(f"<b>Your answer:</b> {item['answer']}", styles["Normal"]))
        story.append(Paragraph(f"<b>Score:</b> {item['score']} / 100", styles["Normal"]))
        story.append(Paragraph(f"<b>Feedback:</b> {item['feedback']}", styles["Normal"]))
        story.append(Paragraph(f"<b>Suggested answer:</b> {item['suggested_answer']}", styles["Normal"]))
        story.append(Spacer(1, 8))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()
