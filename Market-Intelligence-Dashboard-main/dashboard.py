# dashboard.py
import streamlit as st
import pandas as pd
import plotly.express as px
import requests
from bs4 import BeautifulSoup
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
import datetime
import re
import snscrape.modules.twitter as sntwitter

# -------------------- CONFIG --------------------
st.set_page_config(page_title="Market Intelligence Dashboard", layout="wide")
analyzer = SentimentIntensityAnalyzer()

# -------------------- CSS --------------------
st.markdown("""
<style>
.stApp { background: linear-gradient(135deg, #a1c4fd, #c2e9fb, #e0c3fc); font-family: 'Poppins', sans-serif; }

.main-title {
    text-align: center; padding: 22px; border-radius: 18px;
    border: 2px solid #00fff0; box-shadow: 0 0 20px rgba(0,255,240,0.45);
    color: #00ffd5; font-size: 36px; font-weight: 800; text-shadow: 2px 2px 6px rgba(0,0,0,0.2);
    margin-bottom: 20px;
}
.kpi-card {padding: 16px; border-radius: 14px; text-align: center; font-weight: 700; color: white; margin-bottom:10px; transition:0.3s;}
.kpi-card.total {background: #4b0082;}
.kpi-card.positive {background: #006400;}
.kpi-card.neutral {background: #b8860b;}
.kpi-card.negative {background: #8b0000;}
.card {padding: 14px; border-radius: 12px; margin: 12px 0; box-shadow: 0 0 10px rgba(0,0,0,0.35); transition: 0.3s; font-weight: 500;}
.card.positive {border-left: 6px solid #006400; background: rgba(0,100,0,0.1); color:#006400;}
.card.neutral {border-left: 6px solid #b8860b; background: rgba(184,134,11,0.1); color:#b8860b;}
.card.negative {border-left: 6px solid #8b0000; background: rgba(139,0,0,0.1); color:#8b0000;}
.card b {color: inherit;} .card small { color: rgba(0,0,0,0.6);}
.stPlotlyChart > div {background: transparent !important;}
</style>
""", unsafe_allow_html=True)

# -------------------- HELPER FUNCTIONS --------------------
def fetch_news_data(keyword, max_articles=10):
    url = f"https://news.google.com/rss/search?q={keyword}"
    try:
        res = requests.get(url, timeout=10)
        res.raise_for_status()
    except:
        return []
    soup = BeautifulSoup(res.content, features="xml")
    news_items = []
    for item in soup.findAll("item")[:max_articles]:
        title = item.title.text if item.title else ""
        desc = item.description.text if item.description else ""
        date_str = item.pubDate.text if item.pubDate else ""
        try:
            date = datetime.datetime.strptime(date_str, "%a, %d %b %Y %H:%M:%S %Z").date()
        except:
            date = None
        clean_desc = re.sub(r"\s+", " ", BeautifulSoup(desc, "html.parser").get_text()).strip()
        if len(clean_desc) > 250: clean_desc = clean_desc[:247] + "..."
        score = analyzer.polarity_scores(title + " " + clean_desc)["compound"]
        sentiment = "positive" if score>0.1 else "negative" if score<-0.1 else "neutral"
        news_items.append({"title": title, "description": clean_desc, "date": date, "sentiment": sentiment, "score": score})
    return news_items

def news_trend_over_time(news_items):
    df = pd.DataFrame(news_items)
    if df.empty or "date" not in df.columns: return pd.DataFrame()
    df = df.dropna(subset=["date"])
    return df.groupby("date").size().reset_index(name="Google News")

def avg_sentiment_over_time(news_items):
    df = pd.DataFrame(news_items)
    if df.empty or "date" not in df.columns: return pd.DataFrame()
    df = df.dropna(subset=["date"])
    return df.groupby("date")["score"].mean().reset_index(name="Avg Sentiment")

def fetch_twitter_trend(keyword, days=90, max_tweets=1000):
    end_date = datetime.date.today()
    start_date = end_date - datetime.timedelta(days=days)
    tweets = []
    query = f'{keyword} since:{start_date} until:{end_date}'
    for i, tweet in enumerate(sntwitter.TwitterSearchScraper(query).get_items()):
        if i >= max_tweets: break
        tweets.append({"date": tweet.date.date()})
    if not tweets: return pd.DataFrame()
    df = pd.DataFrame(tweets)
    trend = df.groupby("date").size().reset_index(name="Twitter Trend")
    trend['Twitter Trend'] = trend['Twitter Trend'] / trend['Twitter Trend'].max() * 100
    return trend

def top_regions(news_items, top_n=10):
    df = pd.DataFrame(news_items)
    if df.empty: return pd.DataFrame()
    df['region'] = df['title'] # proxy
    counts = df['region'].value_counts().reset_index()
    counts.columns = ['region','count']
    return counts.head(top_n)

# -------------------- UI --------------------
st.markdown("<h1 class='main-title'>Market Intelligence Dashboard</h1>", unsafe_allow_html=True)
keyword = st.text_input("Enter topic to analyze", value="Artificial Intelligence")

# ---- Create 4 columns for filters in one row ----
col1, col2, col3, col4 = st.columns(4)

with col1:
    max_news = st.number_input("📰 Max news articles", min_value=3, max_value=30, value=10, step=1)

with col2:
    max_tweets = st.number_input("🐦 Max tweets", min_value=100, max_value=5000, value=1000, step=100)

with col3:
    start_date = st.date_input("📅 Start Date", datetime.date.today() - datetime.timedelta(days=30))

with col4:
    end_date = st.date_input("📆 End Date", datetime.date.today())


if keyword.strip():

    news_items = fetch_news_data(keyword, int(max_news))
    df_news = pd.DataFrame(news_items)
    df_news = df_news[(df_news['date']>=start_date)&(df_news['date']<=end_date)]
    news_trend = news_trend_over_time(df_news)
    sentiment_trend = avg_sentiment_over_time(df_news)
    try: twitter_trend = fetch_twitter_trend(keyword,int((end_date-start_date).days*100))
    except: twitter_trend = pd.DataFrame()
    
    # Combine
    combined = pd.DataFrame()
    if not news_trend.empty and not twitter_trend.empty:
        combined = pd.merge(news_trend,twitter_trend,on="date",how="outer")
        combined['Google News'] = combined['Google News']/combined['Google News'].max()*100
    elif not news_trend.empty: combined = news_trend.copy(); combined['Google News'] = combined['Google News']/combined['Google News'].max()*100
    elif not twitter_trend.empty: combined = twitter_trend.copy()
    
    if not combined.empty:
        y_cols = [c for c in ['Google News','Twitter Trend'] if c in combined.columns]
        st.subheader("📈 Combined Trends: Google News & Twitter")
        fig = px.line(combined,x='date',y=y_cols,markers=True,labels={'value':'Trend (%)','date':'Date','variable':'Source'})
        fig.update_layout(paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(color='black'))
        st.plotly_chart(fig,use_container_width=True)
    
    if not sentiment_trend.empty:
        st.subheader("😊 Average Sentiment Over Time")
        fig_sent = px.line(sentiment_trend,x='date',y='Avg Sentiment',markers=True)
        fig_sent.update_traces(line=dict(color="#4b0082",width=3))
        fig_sent.update_layout(paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(color='black'))
        st.plotly_chart(fig_sent,use_container_width=True)
    
    # KPIs
    counts = df_news['sentiment'].value_counts().to_dict()
    total_news = len(df_news)
    pos_pct = round(counts.get('positive',0)/total_news*100,1) if total_news>0 else 0
    neu_pct = round(counts.get('neutral',0)/total_news*100,1) if total_news>0 else 0
    neg_pct = round(counts.get('negative',0)/total_news*100,1) if total_news>0 else 0
    k1,k2,k3,k4 = st.columns(4)
    k1.markdown(f"<div class='kpi-card total'><h3>Total News</h3><h2>{total_news}</h2></div>",unsafe_allow_html=True)
    k2.markdown(f"<div class='kpi-card positive'><h3>Positive</h3><h2>{counts.get('positive',0)} ({pos_pct}%)</h2></div>",unsafe_allow_html=True)
    k3.markdown(f"<div class='kpi-card neutral'><h3>Neutral</h3><h2>{counts.get('neutral',0)} ({neu_pct}%)</h2></div>",unsafe_allow_html=True)
    k4.markdown(f"<div class='kpi-card negative'><h3>Negative</h3><h2>{counts.get('negative',0)} ({neg_pct}%)</h2></div>",unsafe_allow_html=True)
    # -------------------- SENTIMENT COMPARISON SECTION --------------------
st.markdown("<h2 style='text-align:center; color:#4b0082;'>📰 Sentiment-Based News Comparison</h2>", unsafe_allow_html=True)

col1, col2, col3 = st.columns(3)

# Positive News
with col1:
    st.markdown("<h3 style='color:#006400; text-align:center;'>Positive News 😊</h3>", unsafe_allow_html=True)
    positive_df = df_news[df_news['sentiment'] == 'positive'].head(5)
    if not positive_df.empty:
        for _, row in positive_df.iterrows():
            st.markdown(
                f"<div style='background:rgba(0,128,0,0.1); padding:10px; border-left:5px solid #006400; border-radius:10px; margin-bottom:10px;'>"
                f"<b>{row['title']}</b><br><small>{row['date']}</small><br><span style='color:#006400;'>Sentiment: Positive</span></div>",
                unsafe_allow_html=True
            )
    else:
        st.info("No positive news available.")

# Neutral News
with col2:
    st.markdown("<h3 style='color:#b8860b; text-align:center;'>Neutral News 😐</h3>", unsafe_allow_html=True)
    neutral_df = df_news[df_news['sentiment'] == 'neutral'].head(5)
    if not neutral_df.empty:
        for _, row in neutral_df.iterrows():
            st.markdown(
                f"<div style='background:rgba(184,134,11,0.1); padding:10px; border-left:5px solid #b8860b; border-radius:10px; margin-bottom:10px;'>"
                f"<b>{row['title']}</b><br><small>{row['date']}</small><br><span style='color:#b8860b;'>Sentiment: Neutral</span></div>",
                unsafe_allow_html=True
            )
    else:
        st.info("No neutral news available.")

# Negative News
with col3:
    st.markdown("<h3 style='color:#8b0000; text-align:center;'>Negative News 😔</h3>", unsafe_allow_html=True)
    negative_df = df_news[df_news['sentiment'] == 'negative'].head(5)
    if not negative_df.empty:
        for _, row in negative_df.iterrows():
            st.markdown(
                f"<div style='background:rgba(139,0,0,0.1); padding:10px; border-left:5px solid #8b0000; border-radius:10px; margin-bottom:10px;'>"
                f"<b>{row['title']}</b><br><small>{row['date']}</small><br><span style='color:#8b0000;'>Sentiment: Negative</span></div>",
                unsafe_allow_html=True
            )
    else:
        st.info("No negative news available.")

    # -------------------- MARQUEE SECTION --------------------
if total_news > 0:
    st.markdown("<h3 style='color:#006400; text-align:center;'>🟢 Positive News Headlines</h3>", unsafe_allow_html=True)
    positive_news = df_news[df_news['sentiment'] == 'positive']['title'].tolist()
    if positive_news:
        marquee_html_pos = "<marquee behavior='scroll' direction='left' scrollamount='5' style='color:#006400; font-weight:600; font-size:18px;'>"
        marquee_html_pos += " 🌟 ".join(positive_news)
        marquee_html_pos += "</marquee>"
        st.markdown(marquee_html_pos, unsafe_allow_html=True)
    else:
        st.info("No positive news found in the selected range.")

    st.markdown("<h3 style='color:#8b0000; text-align:center;'>🔴 Negative News Headlines</h3>", unsafe_allow_html=True)
    negative_news = df_news[df_news['sentiment'] == 'negative']['title'].tolist()
    if negative_news:
        marquee_html_neg = "<marquee behavior='scroll' direction='right' scrollamount='5' style='color:#8b0000; font-weight:600; font-size:18px;'>"
        marquee_html_neg += " ⚠️ ".join(negative_news)
        marquee_html_neg += "</marquee>"
        st.markdown(marquee_html_neg, unsafe_allow_html=True)
    else:
        st.info("No negative news found in the selected range.")

    # News Cards
    st.subheader("📰 Latest Market News")
    for _,row in df_news.iterrows():
        sentiment_class = row['sentiment'] if row['sentiment'] in ['positive','neutral','negative'] else 'neutral'
        title_highlight = row['title'].replace(keyword,f"<b style='background-color:yellow'>{keyword}</b>")
        st.markdown(f"<div class='card {sentiment_class}'><b>{title_highlight}</b><br>{row['description']}<br><small>{row['date']}</small><br><b>Sentiment:</b> {row['sentiment'].capitalize()}</div>",unsafe_allow_html=True)
    
    # Top Regions
    regions_df = top_regions(news_items)
    if not regions_df.empty:
       st.subheader("🌍 Top Regions by News Mentions")

# Dropdown to select chart type
chart_type = st.selectbox(
    "Choose Chart Type:",
    [
        
        "Pie Chart",
        "Donut Chart",
        "Bubble Chart",
        "Bar Chart",
        "Line Chart",
        "Area Chart",
        "Geo Map"
    ]
)

# 

# 2️⃣ Pie Chart
if chart_type == "Pie Chart":
    fig_region = px.pie(
        regions_df,
        names='region',
        values='count',
        color_discrete_sequence=px.colors.sequential.Viridis,
        title="Top Regions by News Mentions (Pie Chart)"
    )

# 3️⃣ Donut Chart
elif chart_type == "Donut Chart":
    fig_region = px.pie(
        regions_df,
        names='region',
        values='count',
        hole=0.5,
        color_discrete_sequence=px.colors.sequential.Mint,
        title="Top Regions by News Mentions (Donut Chart)"
    )

# 4️⃣ Bubble Chart
elif chart_type == "Bubble Chart":
    fig_region = px.scatter(
        regions_df,
        x='region',
        y='count',
        size='count',
        color='region',
        hover_name='region',
        size_max=60,
        title="Top Regions by News Mentions (Bubble Chart)"
    )

# 5️⃣ Bar Chart
elif chart_type == "Bar Chart":
    fig_region = px.bar(
        regions_df,
        x='region',
        y='count',
        color='region',
        text='count',
        title="Top Regions by News Mentions (Bar Chart)"
    )
    fig_region.update_traces(textposition='outside')

# 6️⃣ Line Chart
elif chart_type == "Line Chart":
    fig_region = px.line(
        regions_df,
        x='region',
        y='count',
        markers=True,
        title="Top Regions by News Mentions (Line Chart)"
    )

# 7️⃣ Area Chart
elif chart_type == "Area Chart":
    fig_region = px.area(
        regions_df,
        x='region',
        y='count',
        color='region',
        title="Top Regions by News Mentions (Area Chart)"
    )

# 8️⃣ Geo Map (World or Country View)
elif chart_type == "Geo Map":
    fig_region = px.choropleth(
        regions_df,
        locations='region',
        locationmode='country names',  # Works for country names like India, USA, etc.
        color='count',
        hover_name='region',
        color_continuous_scale='Viridis',
        title="Top Regions by News Mentions (Geo Map)"
    )

# 🎨 Common layout styling
fig_region.update_layout(
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(0,0,0,0)',
    font=dict(color='black'),
    title_font=dict(size=18, color='black')
)

# Display chart
st.plotly_chart(fig_region, use_container_width=True)
debug = st.sidebar.checkbox("🧠 Show debug output", value=False)
# -------------------- DEBUG OUTPUT SECTION --------------------
if debug:
    st.markdown("<h3 style='color:#4b0082;'>🧠 Debug Output (Developer Mode)</h3>", unsafe_allow_html=True)
    
    with st.expander("🔹 Raw News Data"):
        st.dataframe(df_news.head(10))
    
    with st.expander("🔹 News Trend Data"):
        st.dataframe(news_trend.head(10))
    
    with st.expander("🔹 Region Counts Data"):
        st.dataframe(regions_df.head(10))

# --- Sentiment Donut Chart ---
if total_news > 0:
    st.subheader("📊 Sentiment Distribution")
    sentiment_df = pd.DataFrame({
        'Sentiment': ['Positive', 'Neutral', 'Negative'],
        'Count': [counts.get('positive',0), counts.get('neutral',0), counts.get('negative',0)]
    })
    fig_donut = px.pie(sentiment_df, names='Sentiment', values='Count', hole=0.5,
                       color='Sentiment',
                       color_discrete_map={'Positive':'#006400','Neutral':'#b8860b','Negative':'#8b0000'})
    fig_donut.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                            legend=dict(font=dict(color='black')))
    st.plotly_chart(fig_donut, use_container_width=True)
# --- Footer with Creator Info ---
st.markdown("""
<div style='text-align:center; margin-top:40px; padding:10px; color:#333; font-size:14px; background: rgba(255,255,255,0.2); border-radius:10px;'>
👩‍💼 Created by <b>Isha</b> — Combined News & Twitter Trends with Sentiment<br>
📧 Contact: <a href='mailto:isha452006@gmail.com' style='color:#007acc;'>isha452006@gmail.com</a>
</div>
""", unsafe_allow_html=True)
