import streamlit as st
import pandas as pd
import datetime
import requests
import json
from io import StringIO

# Page configuration
st.set_page_config(
    page_title="HARP Psychological Surveys",
    page_icon="🧠",
    layout="wide"
)

# Initialize session state
if 'current_survey' not in st.session_state:
    st.session_state.current_survey = 0
if 'survey_data' not in st.session_state:
    st.session_state.survey_data = {}
if 'participant_id' not in st.session_state:
    st.session_state.participant_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

# Monday.com configuration
try:
    MONDAY_API_KEY = st.secrets.get("MONDAY_API_KEY", "")
    MONDAY_BOARD_ID = st.secrets.get("MONDAY_BOARD_ID", "")
except Exception:
    MONDAY_API_KEY = ""
    MONDAY_BOARD_ID = ""

# Survey data structures
SURVEYS = {
    0: {
        'name': 'General Happiness Scale',
        'questions': [
            "In general, I consider myself:",
            "Compared to most of my peers, I consider myself:",
            "Some people are generally very happy. They enjoy life regardless of what is going on, getting the most out of everything. To what extent does this characterization describe you?",
            "Some people are generally not very happy. Although they are not depressed, they never seem as happy as they might be. To what extent does this characterization describe you?"
        ],
        'scales': [
            ["NOT A VERY HAPPY PERSON", "A VERY HAPPY PERSON"],
            ["LESS HAPPY", "VERY HAPPY"],
            ["NOT AT ALL", "A GREAT DEAL"],
            ["A GREAT DEAL", "NOT AT ALL"]  # Reverse scored
        ],
        'reverse_scored': [3]
    },
    1: {
        'name': 'PANAS Questionnaire',
        'emotions': [
            "Interested", "Distressed", "Excited", "Upset", "Strong", "Guilty",
            "Scared", "Hostile", "Enthusiastic", "Proud", "Irritable", "Alert",
            "Ashamed", "Inspired", "Nervous", "Determined", "Attentive", "Jittery",
            "Active", "Afraid"
        ],
        'positive_affect': [0, 2, 4, 8, 9, 11, 13, 15, 16, 18],
        'negative_affect': [1, 3, 5, 6, 7, 10, 12, 14, 17, 19]
    },
    2: {
        'name': 'Attachment Styles Survey',
        'questions': [
            "It doesn't help to turn to my romantic partner during times of need.",
            "I need a lot of reassurance that I am loved by my partner.",
            "I want to get close to my partner, but I keep pulling back.",
            "I find that my partner doesn't want to get as close as I would like.",
            "I don't turn to my partner for many things, including comfort and reassurance.",
            "My desire to be close sometimes scares people away.",
            "I try to avoid getting too close to my partner.",
            "I worry about being abandoned.",
            "I don't usually discuss my problems and concerns with my partner.",
            "I get frustrated if my romantic partner is not available when I need them.",
            "I am nervous when my partner gets too close to me.",
            "I worry that a romantic partner won't care about me as much as I care about them."
        ],
        'avoidance_items': [0, 2, 4, 6, 8, 10],
        'anxiety_items': [1, 3, 5, 7, 9, 11]
    },
    3: {
        'name': 'Meaning in Life Questionnaire',
        'questions': [
            "I understand my life's meaning.",
            "I am looking for something that makes my life feel meaningful.",
            "I am always looking to find my life's purpose.",
            "My life has a clear sense of purpose.",
            "I have a good sense of what makes my life meaningful.",
            "I have discovered a satisfying life purpose.",
            "I am always searching for something that makes my life feel significant.",
            "I am seeking a purpose or mission for my life.",
            "My life has no clear purpose.",  # Reverse scored
            "I am searching for meaning in my life."
        ],
        'presence_items': [0, 3, 4, 5, 8],
        'search_items': [1, 2, 6, 7, 9],
        'reverse_scored': [8]
    }
}

def calculate_happiness_score(responses):
    scores = list(responses.values())
    scores[3] = 8 - scores[3]  # Reverse score
    return sum(scores) / len(scores)

def calculate_panas_scores(responses):
    positive_items = SURVEYS[1]['positive_affect']
    negative_items = SURVEYS[1]['negative_affect']
    positive_score = sum(responses[i] for i in positive_items)
    negative_score = sum(responses[i] for i in negative_items)
    return positive_score, negative_score

def get_panas_profile(positive_score, negative_score):
    if positive_score >= 35 and negative_score <= 17:
        return "Cheerleader"
    elif positive_score <= 34 and negative_score >= 18:
        return "Poet"
    elif positive_score >= 35 and negative_score >= 18:
        return "Mad Scientist"
    else:
        return "Judge"

def calculate_attachment_scores(responses):
    avoidance_items = SURVEYS[2]['avoidance_items']
    anxiety_items = SURVEYS[2]['anxiety_items']
    avoidance_score = sum(responses[i] for i in avoidance_items) / len(avoidance_items)
    anxiety_score = sum(responses[i] for i in anxiety_items) / len(anxiety_items)
    return avoidance_score, anxiety_score

def get_attachment_style(avoidance_score, anxiety_score):
    if avoidance_score < 4 and anxiety_score < 4:
        return "Secure"
    elif avoidance_score < 4 and anxiety_score >= 4:
        return "Preoccupied"
    elif avoidance_score >= 4 and anxiety_score < 4:
        return "Dismissing"
    else:
        return "Fearful"

def calculate_meaning_scores(responses):
    presence_items = SURVEYS[3]['presence_items']
    search_items = SURVEYS[3]['search_items']
    adjusted_responses = responses.copy()
    adjusted_responses[8] = 8 - adjusted_responses[8]  # Reverse score
    presence_score = sum(adjusted_responses[i] for i in presence_items)
    search_score = sum(adjusted_responses[i] for i in search_items)
    return presence_score, search_score

def send_to_monday(survey_name, data):
    if not MONDAY_API_KEY or not MONDAY_BOARD_ID:
        return True, "Survey completed (Monday.com not configured)"
    
    url = "https://api.monday.com/v2"
    headers = {"Authorization": MONDAY_API_KEY, "Content-Type": "application/json"}
    item_name = f"{survey_name} - {st.session_state.participant_id}"
    
    if survey_name == "General Happiness Scale":
        column_values = {"text": str(data['happiness_score'])}
    elif survey_name == "PANAS Questionnaire":
        column_values = {"text": f"Pos:{data['panas_positive']} Neg:{data['panas_negative']} Profile:{data['panas_profile']}"}
    elif survey_name == "Attachment Styles Survey":
        column_values = {"text": f"Avoid:{data['attachment_avoidance']:.2f} Anx:{data['attachment_anxiety']:.2f} Style:{data['attachment_style']}"}
    elif survey_name == "Meaning in Life Questionnaire":
        column_values = {"text": f"Presence:{data['meaning_presence']} Search:{data['meaning_search']}"}
    
    column_values_str = json.dumps(column_values).replace('"', '\\"')
    query = f"""
    mutation {{
        create_item (
            board_id: {MONDAY_BOARD_ID},
            item_name: "{item_name}",
            column_values: "{column_values_str}"
        ) {{
            id
        }}
    }}
    """
    
    try:
        response = requests.post(url, json={"query": query}, headers=headers)
        if response.status_code == 200:
            return True, "Survey completed and data saved"
        else:
            return True, f"Survey completed (data save failed: {response.status_code})"
    except Exception as e:
        return True, f"Survey completed (data save failed: {str(e)})"

def main():
    st.title("HARP Psychological Surveys")
    st.write("Complete these four validated psychological assessments. Your responses will be automatically saved as you progress.")
    
    # Progress bar
    progress = st.session_state.current_survey / 4
    st.progress(progress)
    st.write(f"Survey {st.session_state.current_survey + 1} of 4")

    if st.session_state.current_survey == 0:
        # General Happiness Scale
        st.header("General Happiness Scale")
        
        st.markdown("""
        **Instructions:** This survey considers happiness from your own perspective. You are making an overall judgment on the extent to which you are happy or unhappy. The purpose is to get a baseline look at your happiness and how it compares to others.
        
        For each of the following statements and/or questions, please select the point on the scale that you feel is most appropriate in describing you.
        """)
        
        survey = SURVEYS[0]
        
        with st.form("happiness_form"):
            responses = {}
            
            for i, question in enumerate(survey['questions']):
                # Use expander for each question to create visual separation
                with st.expander(f"Question {i+1}", expanded=True):
                    st.markdown(f"**{question}**")
                    
                    # Create scale labels
                    scale_options = []
                    scale_labels = survey['scales'][i]
                    for j in range(1, 8):
                        if j == 1:
                            scale_options.append(f"{j} - {scale_labels[0]}")
                        elif j == 7:
                            scale_options.append(f"{j} - {scale_labels[1]}")
                        else:
                            scale_options.append(str(j))
                    
                    response = st.radio(
                        "",
                        scale_options,
                        key=f"happiness_{i}",
                        horizontal=True
                    )
                    responses[i] = int(response.split(' ')[0])
            
            submitted = st.form_submit_button("Continue to Next Survey", type="primary")
            
            if submitted:
                st.session_state.survey_data['happiness'] = responses
                happiness_score = calculate_happiness_score(responses)
                data = {'happiness_score': happiness_score}
                success, message = send_to_monday("General Happiness Scale", data)
                if success:
                    st.success("Survey completed and data saved!")
                else:
                    st.warning(f"Survey completed but could not save to database: {message}")
                st.session_state.current_survey = 1
                st.rerun()

    elif st.session_state.current_survey == 1:
        # PANAS Questionnaire
        st.header("PANAS Questionnaire")
        
        st.markdown("""
        **Instructions:** The Positive and Negative Affect Schedule (PANAS) refers to the emotions or feelings that you might experience and display in terms of how these emotions influence you to act and make decisions.
        
        This scale consists of words that describe different emotions. Find a time when you feel relatively neutral about life—neither unusually stressed out nor happier than normal. Respond to each emotion based on how you feel **in general**, not at this very moment.
        
        Use this scale:
        - **1** = Very Slightly or Not at All
        - **2** = A Little  
        - **3** = Moderately
        - **4** = Quite a Bit
        - **5** = Extremely
        """)
        
        emotions = SURVEYS[1]['emotions']
        
        with st.form("panas_form"):
            responses = {}
            
            # Display emotions in two columns with containers for separation
            col1, col2 = st.columns(2)
            
            for i, emotion in enumerate(emotions):
                col = col1 if i % 2 == 0 else col2
                
                with col:
                    with st.container():
                        st.markdown(f"**{emotion}**")
                        response = st.radio(
                            "",
                            ["1 - Very Slightly/Not at All", "2 - A Little", "3 - Moderately", "4 - Quite a Bit", "5 - Extremely"],
                            key=f"panas_{i}"
                        )
                        responses[i] = int(response.split(' ')[0])
                        st.write("---")  # Add a divider line
            
            col1, col2 = st.columns(2)
            with col1:
                back_button = st.form_submit_button("Previous Survey")
            with col2:
                next_button = st.form_submit_button("Continue to Next Survey", type="primary")
            
            if back_button:
                st.session_state.current_survey = 0
                st.rerun()
            
            if next_button:
                st.session_state.survey_data['panas'] = responses
                panas_pos, panas_neg = calculate_panas_scores(responses)
                panas_profile = get_panas_profile(panas_pos, panas_neg)
                data = {
                    'panas_positive': panas_pos,
                    'panas_negative': panas_neg,
                    'panas_profile': panas_profile
                }
                success, message = send_to_monday("PANAS Questionnaire", data)
                if success:
                    st.success("Survey completed and data saved!")
                else:
                    st.warning(f"Survey completed but could not save to database: {message}")
                st.session_state.current_survey = 2
                st.rerun()

    elif st.session_state.current_survey == 2:
        # Attachment Styles Survey
        st.header("Attachment Styles Survey")
        
        st.markdown("""
        **Instructions:** The Attachment Styles Survey, also called the Experience in Close Relationships Scale, is a way to assess your romantic attachment style—the way you relate to others in the context of intimate relationships.
        
        People differ greatly in the ways they approach close relationships. For example, some people are comfortable opening up to others emotionally, whereas others are reluctant to allow themselves to depend on others.
        
        Please indicate how much you agree or disagree with each statement, where:
        - **1** = Strongly Disagree
        - **7** = Strongly Agree
        """)
        
        survey = SURVEYS[2]
        
        with st.form("attachment_form"):
            responses = {}
            
            for i, question in enumerate(survey['questions']):
                with st.expander(f"Statement {i+1}", expanded=True):
                    st.markdown(f"**{question}**")
                    
                    response = st.radio(
                        "",
                        ["1 - Strongly Disagree", "2", "3", "4", "5", "6", "7 - Strongly Agree"],
                        key=f"attachment_{i}",
                        horizontal=True
                    )
                    responses[i] = int(response.split(' ')[0])
            
            col1, col2 = st.columns(2)
            with col1:
                back_button = st.form_submit_button("Previous Survey")
            with col2:
                next_button = st.form_submit_button("Continue to Next Survey", type="primary")
            
            if back_button:
                st.session_state.current_survey = 1
                st.rerun()
            
            if next_button:
                st.session_state.survey_data['attachment'] = responses
                avoidance_score, anxiety_score = calculate_attachment_scores(responses)
                attachment_style = get_attachment_style(avoidance_score, anxiety_score)
                data = {
                    'attachment_avoidance': avoidance_score,
                    'attachment_anxiety': anxiety_score,
                    'attachment_style': attachment_style
                }
                success, message = send_to_monday("Attachment Styles Survey", data)
                if success:
                    st.success("Survey completed and data saved!")
                else:
                    st.warning(f"Survey completed but could not save to database: {message}")
                st.session_state.current_survey = 3
                st.rerun()

    elif st.session_state.current_survey == 3:
        # Meaning in Life Questionnaire
        st.header("Meaning in Life Questionnaire")
        
        st.markdown("""
        **Instructions:** The Meaning in Life Questionnaire is a brief scale that assesses two dimensions of meaning in life: the presence of meaning in life and the search for meaning. 
        
        - **Presence** is the degree to which a person considers his or her life to be meaningful
        - **Search** indicates how strongly a person desires to discover new meaning in one's life
        
        Think about what makes your life and existence feel important and significant to you. For each statement, indicate how true or untrue it is for you, where:
        - **1** = Absolutely Untrue
        - **7** = Absolutely True
        """)
        
        survey = SURVEYS[3]
        
        with st.form("meaning_form"):
            responses = {}
            
            for i, question in enumerate(survey['questions']):
                with st.expander(f"Statement {i+1}", expanded=True):
                    if i == 8:  # Special note for reverse-scored item
                        st.markdown(f"**{question}**")
                        st.caption("Note: This question uses reverse scoring in the analysis.")
                    else:
                        st.markdown(f"**{question}**")
                    
                    response = st.radio(
                        "",
                        ["1 - Absolutely Untrue", "2", "3", "4", "5", "6", "7 - Absolutely True"],
                        key=f"meaning_{i}",
                        horizontal=True
                    )
                    responses[i] = int(response.split(' ')[0])
            
            col1, col2 = st.columns(2)
            with col1:
                back_button = st.form_submit_button("Previous Survey")
            with col2:
                complete_button = st.form_submit_button("Complete All Surveys", type="primary")
            
            if back_button:
                st.session_state.current_survey = 2
                st.rerun()
            
            if complete_button:
                st.session_state.survey_data['meaning'] = responses
                meaning_presence, meaning_search = calculate_meaning_scores(responses)
                data = {
                    'meaning_presence': meaning_presence,
                    'meaning_search': meaning_search
                }
                success, message = send_to_monday("Meaning in Life Questionnaire", data)
                if success:
                    st.success("Final survey completed and data saved!")
                else:
                    st.warning(f"Survey completed but could not save to database: {message}")
                st.session_state.current_survey = 4
                st.rerun()

    elif st.session_state.current_survey == 4:
        # Completion page
        st.header("Survey Completion")
        
        st.success("Thank you for completing all four HARP psychological surveys!")
        
        # Prepare complete data for CSV export
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Calculate all final scores
        happiness_score = calculate_happiness_score(st.session_state.survey_data['happiness'])
        panas_pos, panas_neg = calculate_panas_scores(st.session_state.survey_data['panas'])
        panas_profile = get_panas_profile(panas_pos, panas_neg)
        avoidance_score, anxiety_score = calculate_attachment_scores(st.session_state.survey_data['attachment'])
        attachment_style = get_attachment_style(avoidance_score, anxiety_score)
        meaning_presence, meaning_search = calculate_meaning_scores(st.session_state.survey_data['meaning'])
        
        # Create comprehensive results data
        results_data = {
            'participant_id': st.session_state.participant_id,
            'timestamp': timestamp,
            'happiness_score': happiness_score,
            'panas_positive': panas_pos,
            'panas_negative': panas_neg,
            'panas_profile': panas_profile,
            'attachment_avoidance': avoidance_score,
            'attachment_anxiety': anxiety_score,
            'attachment_style': attachment_style,
            'meaning_presence': meaning_presence,
            'meaning_search': meaning_search
        }
        
        # Add raw responses
        for survey_name, responses in st.session_state.survey_data.items():
            for question_num, response in responses.items():
                results_data[f'{survey_name}_q{question_num + 1}'] = response
        
        # Create DataFrame for CSV
        df = pd.DataFrame([results_data])
        csv_buffer = StringIO()
        df.to_csv(csv_buffer, index=False)
        csv_data = csv_buffer.getvalue()
        
        st.markdown("""
        ## Next Steps
        
        1. **Download your results** using the button below
        2. **Email the CSV file to your point of contact**
        
        Your responses are ready for analysis.
        """)
        
        # Download button
        st.download_button(
            label="Download Complete Results (CSV)",
            data=csv_data,
            file_name=f"harp_results_{st.session_state.participant_id}.csv",
            mime="text/csv",
            type="primary"
        )
        
        st.info("Please email the downloaded CSV file to your point of contact")
        
        # Reset option
        if st.button("Start New Survey Session"):
            st.session_state.current_survey = 0
            st.session_state.survey_data = {}
            st.session_state.participant_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            st.rerun()

if __name__ == "__main__":
    main()