import re

from app.modules.notifications.emails import _FONT, signup_code_email


def test_font_list_has_no_quotes_that_would_end_a_style_attribute() -> None:
    # Styles are written as style='...'; a quote inside the value cuts the attribute short.
    assert "'" not in _FONT and '"' not in _FONT


def test_signup_email_shows_the_code_and_validity() -> None:
    email = signup_code_email(to="a@example.com", code="482913", valid_minutes=10)
    assert email["subject"] == "Your verification code: 482913"
    assert "482913" in email["body_html"]
    assert "Valid for 10 minutes" in email["body_html"]
    assert "482913" in email["body_text"]
    # Every style attribute is closed properly (no stray quote inside it).
    for style in re.findall(r"style='([^']*)'", email["body_html"]):
        assert '"' not in style
