"""A "Copy post" button: copies a BGG post to the clipboard and says "Copied".

Streamlit's own copy control is the small icon in an st.code box's corner, too easy
to miss for the last step of every challenge. This is a real <button> (Tab to it,
Enter or Space to press), drawn in the page (components v2, no iframe), so the
Clipboard API works without iframe permissions. Where the Clipboard API is missing
(an old browser, or a page not served over https), it falls back to a selected
textarea and document.execCommand("copy"). Styles: .copy-post in theme_css.py.
"""
import streamlit as st

_HTML = """
<div class="copy-post">
  <button type="button" class="copy-post-btn">Copy post</button>
  <span class="copy-post-status" role="status" aria-live="polite"></span>
</div>
"""

_JS = """
export default function (component) {
  const { data, parentElement } = component;
  const btn = parentElement.querySelector(".copy-post-btn");
  const status = parentElement.querySelector(".copy-post-status");
  const label = (data && data.label) || "Copy post";
  btn.textContent = label;
  let timer = null;

  const fallback = (text) => {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    ta.remove();
    return ok;
  };

  const say = (text, ok) => {
    btn.textContent = ok ? "Copied" : label;
    btn.classList.toggle("copied", ok);
    status.textContent = text;
    clearTimeout(timer);
    timer = setTimeout(() => {
      btn.textContent = label;
      btn.classList.remove("copied");
      status.textContent = "";
    }, 2500);
  };

  btn.onclick = async () => {
    const text = (data && data.text) || "";
    let ok = false;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        ok = true;
      } else {
        ok = fallback(text);
      }
    } catch (e) {
      ok = fallback(text);
    }
    say(ok ? "Copied to the clipboard. Paste it on BGG." :
             "Couldn't copy. Select the text in the box below and copy it.", ok);
  };

  return () => { clearTimeout(timer); };
}
"""

_copy_post = st.components.v2.component(
    "bgg_tools.copy_post", html=_HTML, js=_JS, isolate_styles=False,
)


def copy_button(text: str, key: str, label: str = "Copy post") -> None:
    """Draw the Copy post button for ``text`` (a BGG post)."""
    _copy_post(data={"text": text, "label": label}, key=key)
