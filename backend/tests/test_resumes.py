from conftest import signup_approve_login

_FAKE_RESULT = {
    "ats_score": 82,
    "missing_keywords": ["Kubernetes"],
    "suggestions": ["Add metrics to experience bullets"],
    "job_recommendations": [{"title": "Backend Developer", "reason": "Python experience"}],
}


def _pdf_bytes() -> bytes:
    stream = b"BT /F1 12 Tf 72 720 Td (Jane Doe Python Developer) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    )
    return bytes(pdf)


def test_stored_resume_analyze_returns_flat_fields(client, monkeypatch):
    from app.services import gemini

    monkeypatch.setattr(gemini, "generate_json", lambda *a, **k: dict(_FAKE_RESULT))
    headers = signup_approve_login(client, "resume.builder@example.com", "Resume Builder")

    created = client.post(
        "/api/resumes",
        json={
            "title": "My Resume",
            "template": "modern",
            "data": {
                "personal": {"name": "Jane Doe", "email": "jane@example.com", "phone": "", "location": "", "summary": "Python dev"},
                "education": [],
                "skills": ["Python"],
                "projects": [],
                "experience": [],
            },
        },
        headers=headers,
    )
    assert created.status_code == 200, created.text

    res = client.post(f"/api/resumes/{created.json()['id']}/analyze", headers=headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["ats_score"] == 82
    assert body["missing_keywords"] == ["Kubernetes"]
    assert body["suggestions"] == ["Add metrics to experience bullets"]
    assert body["job_recommendations"][0]["title"] == "Backend Developer"
    assert body["analysis"]["ats_score"] == 82


def test_pdf_resume_analyze_endpoint(client, monkeypatch):
    from app.services import gemini

    monkeypatch.setattr(gemini, "generate_json", lambda *a, **k: dict(_FAKE_RESULT))
    headers = signup_approve_login(client, "resume.pdf@example.com", "Resume PDF")

    res = client.post(
        "/api/ai/resume/analyze",
        files={"file": ("resume.pdf", _pdf_bytes(), "application/pdf")},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["ats_score"] == 82
    assert "Jane Doe" in body["extracted_text"]
