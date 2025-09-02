import streamlit as st
import os
import sys
import json
import re
from datetime import datetime

# Ensure local `src/` is on sys.path so `hause_agent_naija` can be imported when
# running `streamlit run streamlit_app.py` from the repo root.
ROOT = os.path.dirname(os.path.abspath(__file__))
SRC_PATH = os.path.join(ROOT, "src")
if SRC_PATH not in sys.path:
    sys.path.insert(0, SRC_PATH)

# Load .env and map GEMINI_API_KEY -> OPENAI_API_KEY so crew LLM clients (litellm/openai
# style) can authenticate using the user's Gemini key when OPENAI_API_KEY is not set.
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(ROOT, '.env'))
except Exception:
    # dotenv may not be installed in all environments; that's fine
    pass

if not os.getenv('OPENAI_API_KEY') and os.getenv('GEMINI_API_KEY'):
    os.environ['OPENAI_API_KEY'] = os.getenv('GEMINI_API_KEY')

# Try import; if it fails, try adding repo root and src explicitly and retry once.
try:
    from hause_agent_naija.tools.estate_intel_tool import EstateIntelTool
    from hause_agent_naija.crew import HauseAgentNaija
except ModuleNotFoundError:
    # Fallback: add root and src to sys.path and retry
    for p in (ROOT, SRC_PATH):
        if p not in sys.path:
            sys.path.insert(0, p)
    try:
        from hause_agent_naija.tools.estate_intel_tool import EstateIntelTool
        from hause_agent_naija.crew import HauseAgentNaija
    except Exception as e:
        # Provide a helpful runtime message in the Streamlit UI if imports fail
        import streamlit as _st
        _st.error(f"Failed to import local package 'hause_agent_naija': {e}\nMake sure you're running Streamlit from the project root and that 'src' contains the package.")
        raise

st.set_page_config(page_title="Hause Agent Naija", layout="wide")

st.title("Hause Agent Naija — Live Estate Intelligence")

# Plain UI styles: set system font, constrain report width, limit heading sizes, and prevent overflow
st.markdown(
        """
        <style>
    html, body, .streamlit-container { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial; }
    div[data-testid="stMarkdownContainer"] { max-width: 900px; white-space: normal; word-wrap: break-word; font-size:14px; line-height:1.45; }
    div[data-testid="stMarkdownContainer"] h1 { font-size:20px; margin-bottom:8px; }
    div[data-testid="stMarkdownContainer"] h2 { font-size:16px; margin-bottom:6px; }
    div[data-testid="stMarkdownContainer"] pre, div[data-testid="stMarkdownContainer"] code { white-space:pre-wrap; word-break:break-word; }
    .report-container { max-height:640px; overflow:auto; padding:10px; }
    .stMarkdown { line-height: 1.45; }
        </style>
        """,
        unsafe_allow_html=True,
)


def render_report_ui(report_text: str, summary_lines: int = 6, top_matches: list = None) -> None:
    """Render a short summary and provide the full report inside a scrollable expander.

    This avoids overflowing Markdown and keeps the UI plain. The full markdown is
    available as a read-only text area and can optionally be rendered as formatted
    markdown when the user requests it.
    """
    # Build a short summary from the first few non-empty non-code lines
    lines = []
    in_code = False
    for raw in report_text.splitlines():
        s = raw.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not s:
            continue
        lines.append(s)
        if len(lines) >= summary_lines:
            break

    summary = "\n\n".join(lines) if lines else (report_text[:500] + ("..." if len(report_text) > 500 else ""))

    st.subheader("Report summary")
    st.markdown(summary)

    # If top matches were provided, show a compact table above the full report
    if top_matches:
        try:
            st.subheader("Top matches")
            st.table(top_matches)
        except Exception:
            # If table rendering fails, fall back to simple markdown list
            for m in top_matches:
                st.markdown("- " + ", ".join(f"{k}: {v}" for k, v in (m or {}).items()))

    with st.expander("Full report (markdown)"):
        # Show formatted markdown automatically when possible, but keep raw markdown
        # in a scrollable text area for fidelity & copy/paste.
        md_to_render = None
        try:
            # Preprocess report text: strip common markdown fences and try to extract
            # a pure JSON substring if the report embeds a JSON code block.
            raw = report_text.strip()
            # Look for ```json ... ``` or ``` ... ``` fenced blocks
            m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw, flags=re.IGNORECASE)
            if m:
                candidate = m.group(1).strip()
            else:
                candidate = raw

            # If the candidate contains additional text, try extracting the first JSON
            if not (candidate.startswith('{') or candidate.startswith('[')):
                # find first { or [ and last } or ] and slice
                first_idx = None
                for ch in ('{', '['):
                    idx = candidate.find(ch)
                    if idx != -1 and (first_idx is None or idx < first_idx):
                        first_idx = idx
                last_idx = None
                for ch in ('}', ']'):
                    idx = candidate.rfind(ch)
                    if idx != -1 and (last_idx is None or idx > last_idx):
                        last_idx = idx
                if first_idx is not None and last_idx is not None and last_idx > first_idx:
                    candidate = candidate[first_idx:last_idx+1]

            parsed = json.loads(candidate)

            # If parsed is a dict and contains a 'results' list, render that list as a table
            if isinstance(parsed, dict) and isinstance(parsed.get('results'), list):
                parsed_list = parsed.get('results')
                try:
                    import pandas as _pd
                    df = _pd.json_normalize(parsed_list)
                    st.subheader("Parsed results")
                    st.dataframe(df)
                except Exception:
                    st.subheader("Parsed results")
                    st.table([{k: v for k, v in d.items()} for d in parsed_list])
                # Also create a small markdown summary for the remaining keys
                md_lines = []
                for key, val in parsed.items():
                    if key == 'results':
                        continue
                    md_lines.append(f"**{key}**: `{val}`")
                md_to_render = "\n\n".join(md_lines) if md_lines else None

            # If parsed is a list of dicts, render it as a table (preferred)
            elif isinstance(parsed, list) and all(isinstance(i, dict) for i in parsed):
                try:
                    import pandas as _pd
                    df = _pd.json_normalize(parsed)
                    st.subheader("Parsed list of results")
                    st.dataframe(df)
                except Exception:
                    st.subheader("Parsed list of results")
                    st.table([{k: v for k, v in d.items()} for d in parsed])
                md_to_render = None

            elif isinstance(parsed, dict):
                # For a generic dict, show key/value pairs neatly
                md_lines = []
                for key, val in parsed.items():
                    if isinstance(val, (dict, list)):
                        try:
                            md_lines.append(f"### {key}")
                            md_lines.append('```json')
                            md_lines.append(json.dumps(val, indent=2, ensure_ascii=False))
                            md_lines.append('```')
                        except Exception:
                            md_lines.append(f"**{key}**: `{val}`")
                    else:
                        md_lines.append(f"**{key}**: `{val}`")
                md_to_render = "\n\n".join(md_lines)

            else:
                # Fallback: render as formatted JSON code block
                md_to_render = '```json\n' + json.dumps(parsed, indent=2, ensure_ascii=False) + '\n```'
        except Exception:
            md_to_render = None

        # Fallback: treat the raw report text as markdown if no JSON conversion applied
        if not md_to_render:
            md_to_render = report_text

        # Render formatted markdown by default for better readability
        try:
            st.markdown(md_to_render, unsafe_allow_html=False)
        except Exception:
            # Rendering can fail for unexpected content; fall back silently
            pass

        # Show raw markdown in a scrollable text area for fidelity & copy/paste
        st.text_area("Full report (markdown)", value=report_text, height=420)
        # Add download and copy actions
        try:
            st.download_button("Download report.md", data=report_text, file_name="report.md", mime="text/markdown")
        except Exception:
            # download_button may fail in some envs; ignore
            pass
        # copy-to-clipboard button using JS
        copy_js = f"""
        <button id='copy-report-btn' style='margin-top:8px;'>Copy report to clipboard</button>
        <span id='copy-report-status' style='margin-left:8px;color:green'></span>
        <script>
        const txt = {json.dumps(report_text)};
        document.getElementById('copy-report-btn').onclick = () => navigator.clipboard.writeText(txt)
            .then(()=>{{
                const s = document.getElementById('copy-report-status');
                if(s){{ s.textContent = 'Copied!'; setTimeout(()=>s.textContent='',2000); }}
            }})
            .catch(()=>{{
                const s = document.getElementById('copy-report-status');
                if(s){{ s.textContent = 'Failed to copy'; setTimeout(()=>s.textContent='',2000); }}
            }});
        </script>
        """
        st.markdown(copy_js, unsafe_allow_html=True)


def top_matches_from_results(results: list, user_city: str, budget: float, bedrooms: int, n: int = 3) -> list:
    """Return a small list of top matches from raw results using simple heuristics.

    Heuristic: prefer listings in the preferred city, that meet/exceed bedroom count,
    within budget, and lower price.
    """
    if not results:
        return []

    def key_fn(item):
        if not isinstance(item, dict):
            return (0, 0, float('inf'))
        price = item.get('Price_NGN') or item.get('price') or item.get('price_ngn') or item.get('price_ng')
        try:
            price_val = float(price)
        except Exception:
            price_val = float('inf')
        city = (item.get('City') or item.get('city') or '').lower()
        bedrooms_val = item.get('Bedrooms') or item.get('bedrooms') or 0
        try:
            bedrooms_val = int(bedrooms_val)
        except Exception:
            bedrooms_val = 0

        city_match = 1 if user_city and user_city.strip().lower() and user_city.strip().lower() in city else 0
        bedrooms_ok = 1 if bedrooms_val >= (bedrooms or 0) else 0
        within_budget = 1 if (budget and price_val != float('inf') and price_val <= float(budget)) else 0
        # sort by: within_budget desc, bedrooms_ok desc, city_match desc, price asc
        return ( -within_budget, -bedrooms_ok, -city_match, price_val)

    sorted_results = sorted(results, key=key_fn)
    top = []
    for r in sorted_results[:n]:
        if not isinstance(r, dict):
            continue
        top.append({
            'City': r.get('City') or r.get('city'),
            'Area': r.get('Area') or r.get('area') or r.get('neighborhood'),
            'Price_NGN': r.get('Price_NGN') or r.get('price') or r.get('price_ngn'),
            'Bedrooms': r.get('Bedrooms') or r.get('bedrooms'),
            'Source': r.get('Source') or r.get('source'),
            'Contact': r.get('Contact') or r.get('contact')
        })
    return top


st.sidebar.header("Insert your API & demo details")
api_key = st.sidebar.text_input("Estate Intel API Key", value=os.getenv("ESTATE_INTEL_API_KEY", ""))
endpoint = st.sidebar.selectbox("Endpoint", ["locations", "prices", "indices", "property"])
sector = st.sidebar.selectbox("Sector", ["residential", "land", "commercial"])
country_code = st.sidebar.text_input("Country Code (optional)", value="NG")
slug = st.sidebar.text_input("Slug (optional)")
location_query = st.sidebar.text_input("Location / City (optional)", value="Lagos")
limit = st.sidebar.number_input("Limit", min_value=1, max_value=100, value=10)
cache_ttl = st.sidebar.number_input("Cache TTL (seconds)", min_value=0, value=300)

st.sidebar.markdown("---")
st.sidebar.header("Crew Inputs")
user_budget = st.sidebar.number_input("User budget (NGN)", value=5000000)
user_city = st.sidebar.text_input("Preferred city", value="Lagos")
user_bedrooms = st.sidebar.number_input("Bedrooms", min_value=0, value=3)
_env_mock = os.getenv('MOCK_MODE') or os.getenv('USE_MOCKS')
default_mock = True if str(_env_mock).lower() in ('1', 'true', 'yes', 'y') else False
mock_mode = st.sidebar.checkbox("Use mocked/demo data (no API/LLM calls)", value=default_mock, help="Enable to demo without calling live APIs or LLMs")

# Optional: keep LLM provider/key hidden in an expander to reduce clutter
with st.sidebar.expander("LLM / Gemini key (optional)", expanded=False):
    llm_provider = st.selectbox("LLM provider", ["gemini", "openai"], index=0)
    llm_key = st.text_input("LLM API Key (Gemini/OpenAI)", value=os.getenv('GEMINI_API_KEY', ''))

st.markdown("---")

# Single combined action: fetch estate data (or use mock), show it, then run the crew and
# render the final report. This removes the need for separate buttons.
if st.button("Generate Result"):
    # Fetch estate data first
    with st.spinner("Fetching estate data..."):
        if mock_mode:
            results = [
                {"City": "Lagos", "Area": "Lekki Phase 1", "Price_NGN": 7000000, "Bedrooms": 4, "Availability": "Immediately", "Contact": "+2348034567890", "Source": "PropertyPro.ng"},
                {"City": "Lagos", "Area": "Ikeja", "Price_NGN": 3500000, "Bedrooms": 3, "Availability": "Immediately", "Contact": "+2349012345678", "Source": "PropertyPro.ng"},
                {"City": "Abuja", "Area": "Maitama", "Price_NGN": 15000000, "Bedrooms": 5, "Availability": "2024-09-01", "Contact": "+2349098765432", "Source": "PrivateProperty.com.ng"},
            ]
            resp = None
        else:
            tool = EstateIntelTool()
            q = location_query.strip() if location_query else None
            resp = tool._run(query=q, api_key=api_key or None, sector=sector, country_code=country_code or None, slug=slug or None, limit=limit, endpoint=endpoint, cache_ttl=cache_ttl)

    # Normalize response
    results = None if 'results' not in locals() else results
    if resp is not None:
        if isinstance(resp, dict) and "results" in resp and isinstance(resp["results"], list):
            results = resp["results"]
        elif isinstance(resp, dict) and resp.get("success") and isinstance(resp.get("results"), list):
            results = resp.get("results")
        elif isinstance(resp, list):
            results = resp
        else:
            # Render non-list responses compactly and stop
            if isinstance(resp, dict):
                for k, v in resp.items():
                    st.markdown(f"**{k}**: `{v}`")
            else:
                st.write(resp)
            st.stop()

    if not results:
        st.info("No estate results found.")
        st.stop()

    # Show fetched listings
    try:
        import pandas as pd
        df = pd.json_normalize(results)
        st.subheader("Fetched listings")
        st.dataframe(df)
    except Exception:
        st.subheader("Fetched listings")
        if isinstance(results, list) and len(results) > 0 and isinstance(results[0], dict):
            st.table([{k: v for k, v in r.items() if isinstance(v, (str, int, float, bool, type(None)))} for r in results])
        else:
            st.write(results)

    st.download_button(label="Download fetched JSON", data=json.dumps(results, indent=2), file_name="estate_results.json", mime="application/json")

    # Now run the crew pipeline using the same UI-provided LLM key and inputs
    with st.spinner("Running crew pipeline (scrape → match → risk → report)..."):
        # If mock mode, generate mocked report and show
        if mock_mode:
            report_text = "# Mocked Housing Report\n\nThis is a mocked demo report for **{loc}**.\n\n- 3 top matches, 2 low-risk, 1 verify contact.\n\n(Enable real mode to use live API and LLM.)".format(loc=location_query)
            with open('report.md','w',encoding='utf-8') as f:
                f.write(report_text)
            st.success("Mock demo finished — displaying generated mocked report.md")
            # Provide a small top-matches summary based on the mocked results
            top_matches = top_matches_from_results(results, user_city, user_budget, user_bedrooms, n=3)
            render_report_ui(report_text, top_matches=top_matches)
        else:
            # Ensure LLM key mapping (Gemini -> OPENAI) is applied
            try:
                from dotenv import load_dotenv as _load_dotenv
                _load_dotenv(os.path.join(ROOT, '.env'))
            except Exception:
                pass

            if llm_key:
                if llm_provider == 'gemini':
                    os.environ['OPENAI_API_KEY'] = llm_key
                    os.environ['GEMINI_API_KEY'] = llm_key
                else:
                    os.environ['OPENAI_API_KEY'] = llm_key
            else:
                if not os.getenv('OPENAI_API_KEY') and os.getenv('GEMINI_API_KEY'):
                    os.environ['OPENAI_API_KEY'] = os.getenv('GEMINI_API_KEY')

            if not os.getenv('OPENAI_API_KEY'):
                st.error("No LLM API key found. Please paste your Gemini or OpenAI API key into 'LLM API Key' in the sidebar before generating results.")
                st.stop()

            # instantiate crew and tools and run
            crew_instance = HauseAgentNaija()
            estate_tool = EstateIntelTool()
            setattr(crew_instance, "_tool_registry", {"estate_tool": estate_tool})

            inputs = {
                'topic': 'Housing search',
                'user_budget': str(user_budget),
                'user_city': user_city,
                'user_bedrooms': str(user_bedrooms),
                'location_query': location_query,
                'current_year': str(datetime.now().year)
            }

            try:
                crew_instance.crew().kickoff(inputs=inputs)
                st.success("Crew run finished — displaying generated report.md")
                try:
                    with open('report.md','r',encoding='utf-8') as f:
                        report_text = f.read()
                        # provide top matches summary alongside the full report
                        top_matches = top_matches_from_results(results, user_city, user_budget, user_bedrooms, n=3)
                        render_report_ui(report_text, top_matches=top_matches)
                except Exception as e:
                    st.warning(f'Could not open report.md: {e}')
            except Exception as e:
                msg = str(e)
                if 'api_key' in msg.lower() or 'authentication' in msg.lower():
                    st.error("Authentication to the LLM failed. Ensure you provided a valid Gemini or OpenAI API key in the sidebar, or set GEMINI_API_KEY/OPENAI_API_KEY in .env.")
                else:
                    st.error(f'Crew run failed: {e}')

st.markdown("---")
st.write("Project: live demo of the Estate Intel integrated agents.")


