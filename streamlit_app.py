import streamlit as st
import os
import sys
import json
import re
from datetime import datetime
import time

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

st.set_page_config(page_title="Hause Agent Naija", layout="wide", page_icon="🏠")

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        text-align: center;
        color: #2E8B57;
        font-size: 3rem;
        margin-bottom: 1rem;
        font-weight: bold;
    }
    
    .sub-header {
        text-align: center;
        color: #666;
        font-size: 1.2rem;
        margin-bottom: 2rem;
    }
    
    .chat-container {
        background-color: #f8f9fa;
        border-radius: 10px;
        padding: 20px;
        margin: 20px 0;
        border-left: 4px solid #2E8B57;
    }
    
    .property-card {
        background: white;
        border-radius: 10px;
        padding: 20px;
        margin: 15px 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        border-left: 4px solid #2E8B57;
    }
    
    .property-title {
        color: #2E8B57;
        font-size: 1.4rem;
        font-weight: bold;
        margin-bottom: 10px;
    }
    
    .property-price {
        color: #e74c3c;
        font-size: 1.3rem;
        font-weight: bold;
    }
    
    .property-details {
        color: #555;
        margin: 10px 0;
    }
    
    .risk-flag {
        background-color: #fff3cd;
        border: 1px solid #ffeaa7;
        border-radius: 5px;
        padding: 10px;
        margin: 10px 0;
    }
    
    .safety-note {
        background-color: #d1ecf1;
        border: 1px solid #bee5eb;
        border-radius: 5px;
        padding: 10px;
        margin: 10px 0;
    }
    
    .status-processing {
        color: #f39c12;
        font-weight: bold;
    }
    
    .status-complete {
        color: #27ae60;
        font-weight: bold;
    }
    
    .tips-section {
        background-color: #e8f5e8;
        border-radius: 10px;
        padding: 20px;
        margin: 20px 0;
    }
    
    .example-queries {
        background-color: #f0f8ff;
        border-radius: 10px;
        padding: 15px;
        margin: 15px 0;
    }
</style>
""", unsafe_allow_html=True)

def parse_natural_language_query(query: str) -> dict:
    """Parse natural language input to extract housing preferences."""
    query_lower = query.lower()
    
    # Extract budget
    budget_patterns = [
        r'budget.*?(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:million|m)',
        r'(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:million|m).*?budget',
        r'under.*?(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:million|m)',
        r'(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:million|m)',
        r'₦\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:million|m)?',
        r'ngn\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:million|m)?'
    ]
    
    budget = 5000000  # default
    for pattern in budget_patterns:
        match = re.search(pattern, query_lower)
        if match:
            amount = float(match.group(1).replace(',', ''))
            if 'million' in match.group(0) or 'm' in match.group(0):
                budget = amount * 1000000
            else:
                budget = amount
            break
    
    # Extract bedrooms
    bedroom_patterns = [
        r'(\d+)\s*(?:bedroom|bed|br)',
        r'(\d+)\s*bed',
        r'(\d+)br',
    ]
    
    bedrooms = 3  # default
    for pattern in bedroom_patterns:
        match = re.search(pattern, query_lower)
        if match:
            bedrooms = int(match.group(1))
            break
    
    # Extract city
    nigerian_cities = [
        'lagos', 'abuja', 'port harcourt', 'kano', 'ibadan', 'kaduna', 
        'benin', 'jos', 'ilorin', 'enugu', 'aba', 'onitsha', 'warri',
        'sokoto', 'calabar', 'uyo', 'makurdi', 'bauchi', 'gombe', 'yola'
    ]
    
    city = "Lagos"  # default
    for city_name in nigerian_cities:
        if city_name in query_lower:
            city = city_name.title()
            break
    
    # Extract other preferences
    furnished = 'furnished' in query_lower and 'unfurnished' not in query_lower
    
    return {
        'budget': budget,
        'bedrooms': bedrooms,
        'city': city,
        'furnished': furnished,
        'query': query
    }

def display_property_card(property_data: dict):
    """Display a single property as a card."""
    with st.container():
        st.markdown(f"""
        <div class="property-card">
            <div class="property-title">{property_data.get('Area', 'Unknown Area')}, {property_data.get('City', 'Unknown City')}</div>
            <div class="property-price">₦{property_data.get('Price_NGN', 0):,}</div>
            <div class="property-details">
                🛏️ {property_data.get('Bedrooms', 'N/A')} bedrooms | 
                📅 Available: {property_data.get('Availability', 'N/A')} | 
                📱 Contact: {property_data.get('Contact', 'N/A')}
            </div>
            <div class="property-details">
                📍 Source: {property_data.get('Source', 'N/A')}
            </div>
        """, unsafe_allow_html=True)
        
        # Display risk flags if any
        risk_flags = property_data.get('RiskFlags', [])
        if risk_flags:
            st.markdown('<div class="risk-flag">', unsafe_allow_html=True)
            st.write("⚠️ **Risk Flags:**")
            for flag in risk_flags:
                if isinstance(flag, dict):
                    st.write(f"- **{flag.get('Flag', 'Unknown')}**: {flag.get('Reason', 'No reason provided')} (Confidence: {flag.get('Confidence', 0)*100:.0f}%)")
            st.markdown('</div>', unsafe_allow_html=True)
        
        # Display safety notes
        safety_notes = property_data.get('SafetyNotes', '')
        if safety_notes:
            st.markdown(f'<div class="safety-note">🛡️ <strong>Safety Notes:</strong> {safety_notes}</div>', unsafe_allow_html=True)
        
        # Display commute info if available
        commute_info = property_data.get('CommuteToVictoriaIsland', '')
        if commute_info and commute_info != 'N/A':
            st.markdown(f'<div class="property-details">🚗 <strong>Commute:</strong> {commute_info}</div>', unsafe_allow_html=True)
        
        st.markdown('</div>', unsafe_allow_html=True)

def display_negotiation_tips(tips_text: str):
    """Extract and display negotiation tips from the report."""
    st.markdown('<div class="tips-section">', unsafe_allow_html=True)
    st.write("## 💡 Negotiation Tips & Next Steps")
    
    # Try to extract the tips section from the markdown
    tips_match = re.search(r'\*\*Recommended Next Steps.*?\*\*:(.*?)(?:\n\n|\Z)', tips_text, re.DOTALL)
    if tips_match:
        tips_content = tips_match.group(1).strip()
        # Split by numbered points
        tips_list = re.split(r'\n\d+\.', tips_content)
        for i, tip in enumerate(tips_list[1:], 1):  # Skip first empty element
            tip = tip.strip()
            if tip:
                st.write(f"**{i}.** {tip}")
    else:
        # Fallback: show some general tips
        general_tips = [
            "Always verify property details independently using Google Maps and online searches.",
            "Check agent credentials thoroughly - look for registered business information.",
            "Conduct physical inspection before signing any agreement.",
            "Negotiate price and payment terms - this is common in Nigeria.",
            "Seek legal counsel before signing lease agreements.",
            "Use secure payment methods like bank transfers, avoid large cash payments.",
            "Verify security measures at the property.",
            "Clarify utility payment responsibilities.",
            "Ensure lease agreement is clear and legally binding.",
            "Trust your instincts - if something feels off, walk away."
        ]
        for i, tip in enumerate(general_tips, 1):
            st.write(f"**{i}.** {tip}")
    
    st.markdown('</div>', unsafe_allow_html=True)

# Initialize session state
if 'search_results' not in st.session_state:
    st.session_state.search_results = None
if 'last_query' not in st.session_state:
    st.session_state.last_query = ""
if 'is_processing' not in st.session_state:
    st.session_state.is_processing = False

# Main UI
st.markdown('<div class="main-header">🏠 Hause Agent Naija</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Your AI-Powered Nigerian Housing Assistant</div>', unsafe_allow_html=True)

# Example queries section
st.markdown("""
<div class="example-queries">
<strong>Try these example searches:</strong><br>
• "I need a 3 bedroom apartment in Lagos under 5 million naira"<br>
• "Looking for a 2 bedroom furnished place in Abuja, budget 8M"<br>
• "Find me a 4 bedroom house in Port Harcourt for 6 million"<br>
• "2br apartment in Ikeja Lagos, budget 3.5 million furnished"
</div>
""", unsafe_allow_html=True)

# Main search interface
search_query = st.text_input(
    "🔍 Tell me what kind of home you're looking for:",
    placeholder="e.g., I need a 3 bedroom apartment in Lagos under 5 million naira",
    key="search_input"
)

# Sidebar for API configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    
    # API Settings
    with st.expander("API Settings", expanded=False):
        api_key = st.text_input("Estate Intel API Key", value=os.getenv("ESTATE_INTEL_API_KEY", ""), type="password")
        llm_key = st.text_input("LLM API Key (Gemini/OpenAI)", value=os.getenv('GEMINI_API_KEY', ''), type="password")
        llm_provider = st.selectbox("LLM Provider", ["gemini", "openai"], index=0)
    
    # Mock mode toggle
    _env_mock = os.getenv('MOCK_MODE') or os.getenv('USE_MOCKS')
    default_mock = True if str(_env_mock).lower() in ('1', 'true', 'yes', 'y') else False
    mock_mode = st.checkbox("Demo Mode (No API calls)", value=default_mock, 
                           help="Use sample data for demonstration")
    
    if mock_mode:
        st.info("🎭 Demo mode enabled - using sample data")
    else:
        st.warning("🔴 Live mode - requires valid API keys")

# Process search when query changes or is submitted
if search_query and search_query != st.session_state.last_query and not st.session_state.is_processing:
    st.session_state.last_query = search_query
    st.session_state.is_processing = True
    
    # Parse the natural language query
    preferences = parse_natural_language_query(search_query)
    
    # Display parsed preferences
    with st.container():
        st.markdown('<div class="chat-container">', unsafe_allow_html=True)
        st.write(f"**Understanding your request:**")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Budget", f"₦{preferences['budget']:,}")
        with col2:
            st.metric("Bedrooms", preferences['bedrooms'])
        with col3:
            st.metric("City", preferences['city'])
        with col4:
            st.metric("Furnished", "Yes" if preferences['furnished'] else "No")
        st.markdown('</div>', unsafe_allow_html=True)
    
    # Show processing status
    status_container = st.container()
    with status_container:
        st.markdown('<div class="status-processing">🔄 Processing your request...</div>', unsafe_allow_html=True)
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        # Simulate processing steps
        status_text.text("Step 1/4: Fetching available properties...")
        progress_bar.progress(25)
        time.sleep(1)
        
        status_text.text("Step 2/4: Matching your preferences...")
        progress_bar.progress(50)
        time.sleep(1)
        
        status_text.text("Step 3/4: Checking for risks and scams...")
        progress_bar.progress(75)
        time.sleep(1)
        
        status_text.text("Step 4/4: Generating your personalized report...")
        progress_bar.progress(100)
        time.sleep(1)
    
    # Process the request
    try:
        if mock_mode:
            # Use mock data
            mock_results = [
                {
                    "City": preferences['city'],
                    "Area": "Lekki Phase 1" if preferences['city'] == "Lagos" else "Maitama",
                    "Price_NGN": min(preferences['budget'] * 0.8, 7000000),
                    "Bedrooms": preferences['bedrooms'],
                    "Availability": "Immediately",
                    "Contact": "+2348034567890",
                    "Source": "PropertyPro.ng",
                    "Furnished": preferences['furnished'],
                    "RiskFlags": [],
                    "AffordabilityBand": "Affordable",
                    "SafetyNotes": f"Generally considered a safe area in {preferences['city']}.",
                    "CommuteToVictoriaIsland": "Estimated 20-25 minutes" if preferences['city'] == "Lagos" else "N/A"
                },
                {
                    "City": preferences['city'],
                    "Area": "Ikeja" if preferences['city'] == "Lagos" else "Garki",
                    "Price_NGN": min(preferences['budget'] * 0.6, 4500000),
                    "Bedrooms": preferences['bedrooms'],
                    "Availability": "2024-10-01",
                    "Contact": "+2349012345678",
                    "Source": "ToLet.com.ng",
                    "Furnished": preferences['furnished'],
                    "RiskFlags": [],
                    "AffordabilityBand": "Very Affordable",
                    "SafetyNotes": "Verify specific neighborhood security measures.",
                    "CommuteToVictoriaIsland": "Estimated 30-40 minutes" if preferences['city'] == "Lagos" else "N/A"
                }
            ]
            
            # Create mock report text
            report_text = f"""# Housing Report for {preferences['city']}

Based on your budget of ₦{preferences['budget']:,} for a {preferences['bedrooms']} bedroom {'furnished' if preferences['furnished'] else 'unfurnished'} property in {preferences['city']}, here are your best options:

**Recommended Next Steps and Negotiation Tips:**

1. **Verify Property Details:** Independently verify the property's existence and details using Google Maps and online searches.
2. **Agent Verification:** Check agent credentials thoroughly and look for registered business information.
3. **Physical Inspection:** Conduct thorough inspection before signing any agreement.
4. **Negotiation:** Price negotiation is common in Nigeria - research average prices for the area.
5. **Legal Counsel:** Seek legal advice before signing lease agreements.
"""
            
            st.session_state.search_results = {
                'properties': mock_results,
                'report': report_text,
                'preferences': preferences
            }
            
        else:
            # Real processing
            if not llm_key:
                st.error("❌ Please provide an LLM API key in the sidebar for live mode.")
                st.session_state.is_processing = False
                st.stop()
            
            # Set up environment
            if llm_provider == 'gemini':
                os.environ['OPENAI_API_KEY'] = llm_key
                os.environ['GEMINI_API_KEY'] = llm_key
            else:
                os.environ['OPENAI_API_KEY'] = llm_key
            
            # Run the crew
            crew_instance = HauseAgentNaija()
            estate_tool = EstateIntelTool()
            setattr(crew_instance, "_tool_registry", {"estate_tool": estate_tool})
            
            inputs = {
                'topic': 'Housing search',
                'user_budget': str(preferences['budget']),
                'user_city': preferences['city'],
                'user_bedrooms': str(preferences['bedrooms']),
                'location_query': preferences['city'],
                'current_year': str(datetime.now().year)
            }
            
            crew_instance.crew().kickoff(inputs=inputs)
            
            # Read the generated report
            try:
                with open('report.md', 'r', encoding='utf-8') as f:
                    report_content = f.read()
                    
                # Try to extract JSON from the report
                json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', report_content, re.IGNORECASE)
                properties = []
                if json_match:
                    try:
                        properties = json.loads(json_match.group(1).strip())
                    except:
                        properties = []
                
                st.session_state.search_results = {
                    'properties': properties,
                    'report': report_content,
                    'preferences': preferences
                }
            except FileNotFoundError:
                st.error("❌ Report file not found. Please try again.")
                st.session_state.is_processing = False
                st.stop()
        
        # Clear processing status
        status_container.empty()
        st.markdown('<div class="status-complete">✅ Search completed successfully!</div>', unsafe_allow_html=True)
        
    except Exception as e:
        st.error(f"❌ An error occurred: {str(e)}")
        status_container.empty()
    
    st.session_state.is_processing = False

# Display results if available
if st.session_state.search_results and not st.session_state.is_processing:
    results = st.session_state.search_results
    
    st.write("---")
    st.write(f"## 🏡 Found {len(results['properties'])} properties matching your criteria")
    
    # Display properties as cards
    for i, property_data in enumerate(results['properties'], 1):
        st.write(f"### Property {i}")
        display_property_card(property_data)
    
    # Display negotiation tips
    if 'report' in results:
        display_negotiation_tips(results['report'])
    
    # Download options
    st.write("---")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 Search Again"):
            st.session_state.search_results = None
            st.session_state.last_query = ""
            st.rerun()
    
    with col2:
        if 'report' in results:
            st.download_button(
                "📄 Download Full Report",
                data=results['report'],
                file_name=f"housing_report_{results['preferences']['city']}_{datetime.now().strftime('%Y%m%d')}.md",
                mime="text/markdown"
            )

# Footer
st.write("---")
st.markdown("""
<div style="text-align: center; color: #666; padding: 20px;">
    <p>🏠 <strong>Hause Agent Naija</strong> - Your trusted AI assistant for finding homes in Nigeria</p>
    <p>Built with ❤️ for Nigerian home seekers</p>
</div>
""", unsafe_allow_html=True)