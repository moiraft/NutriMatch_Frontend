import html
import streamlit.components.v1 as components


def esc(value):
    return html.escape(str(value))


def scroll_page_to_top(nonce: int):
    components.html(
        f"""
        <script>
        // nonce: {nonce}
        (function () {{
            const doc = window.parent ? window.parent.document : document;
            const win = window.parent || window;

            function resetScroll() {{
                try {{ win.scrollTo({{ top: 0, left: 0, behavior: "instant" }}); }} catch (e) {{}}
                if (doc.documentElement) doc.documentElement.scrollTop = 0;
                if (doc.body) doc.body.scrollTop = 0;

                const candidates = doc.querySelectorAll(
                    'section.main, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stApp"]'
                );
                candidates.forEach((el) => {{
                    el.scrollTop = 0;
                    if (typeof el.scrollTo === "function") {{
                        try {{ el.scrollTo({{ top: 0, left: 0, behavior: "instant" }}); }} catch (e) {{}}
                    }}
                }});
            }}

            resetScroll();
            win.requestAnimationFrame(resetScroll);
            setTimeout(resetScroll, 80);
            setTimeout(resetScroll, 250);
        }})();
        </script>
        """,
        height=1,
    )
