import streamlit as st


def apply_styles():
    st.markdown("""
    <style>
    :root{--alabaster:#FAFAF9;--white:#FFFFFF;--stone:#F5F5F4;--ink:#1C1917;--slate:#57534E;--forest:#14532D;--forest-hover:#166534;--terracotta:#C2410C;--border:#E7E5E4}
    html,body,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:var(--alabaster);color:var(--ink)}
    [data-testid="stHeader"]{background:rgba(250,250,249,.95);height:0}
    [data-testid="stToolbar"],[data-testid="stSidebarCollapsedControl"]{display:none}
    [data-testid="stSidebar"]{background:var(--stone);border-right:1px solid var(--border)}
    .block-container,.stApp .main .block-container,section.main>div.block-container,[data-testid="stAppViewBlockContainer"]{max-width:100%!important;width:100%!important;padding-left:2.5rem!important;padding-right:2.5rem!important;padding-top:1.5rem!important;padding-bottom:3rem!important;margin:0!important}
    .landing-wrap,.nav-bar,.hero-grid,.topbar{max-width:100%!important;width:100%!important;margin-left:0!important;margin-right:0!important}
    [data-testid="stHeaderActionElements"]{display:none!important}
    [data-testid="stHorizontalBlock"]{width:100%;margin-left:0!important;margin-right:0!important}
    p,label,.stRadio,[data-testid="stMarkdownContainer"],h1,h2,h3,h4{color:var(--ink)}
    p{color:var(--slate)}h1,h2,h3,h4{font-family:Georgia,"Times New Roman",serif}
    [data-testid="stWidgetLabel"] p,[data-testid="stWidgetLabel"] label{color:var(--ink)!important}
    .stTextInput input,.stTextArea textarea,[data-testid="stChatInput"] textarea{background:var(--white)!important;color:var(--ink)!important;border:1px solid var(--border)!important;border-radius:2px!important}
    .stTextInput input::placeholder,.stTextArea textarea::placeholder{color:#78716C!important}
    [data-testid="stFileUploader"]{background:var(--white);border:1px solid var(--border);border-radius:2px;color:var(--ink)}
    [data-testid="stFileUploader"] *{color:var(--ink)}[data-testid="stRadio"] label,[data-testid="stRadio"] p{color:var(--ink)!important}
    [data-testid="stMetric"]{background:var(--white);border:1px solid var(--border);border-radius:2px;padding:14px}
    [data-testid="stMetricLabel"],[data-testid="stMetricValue"]{color:var(--ink)!important}
    .stButton button,.stDownloadButton button{width:auto!important;max-width:100%;min-height:40px;padding:.5rem 1rem!important;white-space:nowrap!important;border-radius:2px!important}
    button[kind="primary"],.stButton button[kind="primary"]{background:var(--forest)!important;border:1px solid var(--forest)!important;color:#fff!important;white-space:nowrap!important}
    button[kind="primary"] p,.stButton button[kind="primary"] p{color:#fff!important}
    [data-testid="stBaseButton-primary"] [data-testid="stMarkdownContainer"] p{color:#fff!important}
    button[data-testid="stBaseButton-primary"][kind="primary"] [data-testid="stMarkdownContainer"] p{color:#FFFFFF!important}
    [data-testid="stHorizontalBlock"]:has(.topbar-marker) button[kind="primary"] [data-testid="stMarkdownContainer"] p{color:#fff!important}
    button[kind="primary"] [data-testid="stMarkdownContainer"],button[kind="primary"] [data-testid="stMarkdownContainer"] *{color:#FFFFFF!important}
    button[kind="primary"]:hover{background:var(--forest-hover)!important;border-color:var(--forest-hover)!important}
    .stButton button:not([kind="primary"]),.stDownloadButton button{background:var(--white)!important;color:var(--ink)!important;border:1px solid var(--border)!important;border-radius:2px!important;white-space:nowrap!important}
    [data-testid="stAppViewBlockContainer"]:has(#top)>div{max-width:1200px;margin-left:auto!important;margin-right:auto!important;padding-left:2rem;padding-right:2rem;box-sizing:border-box}
    [data-testid="stAppViewBlockContainer"]:has(#top) .mf-container,[data-testid="stAppViewBlockContainer"]:has(#top) .st-key-mf-container{max-width:1200px;width:100%;margin-left:auto;margin-right:auto;padding-left:2rem;padding-right:2rem;box-sizing:border-box}
    [data-testid="stAppViewBlockContainer"]:has(#top) .st-key-mf-container [data-testid="stElementContainer"]:has(.landing-footer){max-width:none!important;width:100vw!important;margin-left:calc(50% - 50vw)!important;margin-right:calc(50% - 50vw)!important;padding-left:0!important;padding-right:0!important}
    .topbar{position:sticky;top:0;z-index:99;display:flex;align-items:center;justify-content:space-between;gap:24px;padding:12px 0 16px;margin-bottom:12px;background:var(--alabaster);border-bottom:1px solid var(--border)}
    .wordmark{display:flex;align-items:center;gap:7px;color:var(--ink)!important;font-size:17px;font-weight:700;text-decoration:none;white-space:nowrap}
    .mark{display:grid;place-items:center;width:30px;height:30px;background:var(--forest);color:#fff;font:700 15px "JetBrains Mono",monospace}
    .anchor-links,.landing-links{display:flex;align-items:center;justify-content:center;gap:1.5rem}.anchor-links a,.landing-links a{font-size:12px;color:var(--slate);text-decoration:none;white-space:nowrap}.anchor-links a:hover,.landing-links a:hover{color:var(--forest)}
    .mf-nav{display:flex;align-items:center;justify-content:space-between;gap:1.5rem;width:100%;min-height:58px;padding:9px 0 12px;background:var(--alabaster);border-bottom:1px solid var(--border);white-space:nowrap}
    .mf-nav-brand{display:flex;align-items:center;gap:8px;flex:0 0 auto;color:var(--ink);font-size:17px;font-weight:700;text-decoration:none;white-space:nowrap}
    .mf-nav-links{display:flex;align-items:center;justify-content:center;gap:1.5rem;flex:1 1 auto;white-space:nowrap}
    .mf-nav-links a{font-size:12px;color:var(--slate);text-decoration:none;white-space:nowrap}
    .mf-nav-links a:hover{color:var(--forest)}
    .mf-nav-actions{display:flex;align-items:center;justify-content:flex-end;gap:.6rem;flex:0 0 auto;white-space:nowrap}
    .mf-hero-actions{display:flex;align-items:center;justify-content:flex-start;gap:.75rem;flex-wrap:nowrap;width:max-content;max-width:100%;margin-top:20px}
    .mf-nav .mf-action,.mf-hero-actions .mf-action{display:inline-flex;align-items:center;justify-content:center;min-height:40px;padding:.5rem 1rem;border:1px solid var(--forest);border-radius:2px;color:var(--forest);background:var(--white);font-size:14px;line-height:1.1;text-decoration:none;white-space:nowrap;transition:background-color .15s ease,border-color .15s ease,color .15s ease}
    .mf-nav .mf-action-primary,.mf-hero-actions .mf-action-primary{background:var(--forest);color:var(--white)}
    .mf-nav .mf-action-primary:hover,.mf-hero-actions .mf-action-primary:hover{background:var(--forest-hover);border-color:var(--forest-hover);color:var(--white)}
    .mf-nav .mf-action-secondary:hover,.mf-hero-actions .mf-action-secondary:hover{background:var(--stone);color:var(--forest)}
    .st-key-mf-auth-card{width:100%;max-width:460px;margin:2.5rem auto!important;padding:2rem;background:var(--white);border:1px solid var(--border);border-radius:12px;box-shadow:0 16px 40px rgba(28,25,23,.08);box-sizing:border-box}
    .st-key-mf-auth-card [data-testid="stForm"]{padding:0;border:0;background:transparent}
    .mf-auth-header{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:28px}
    .mf-auth-brand{display:flex;align-items:center;gap:9px;color:var(--ink);font-size:16px;font-weight:700;text-decoration:none;white-space:nowrap}
    .mf-auth-back{color:var(--slate);font-size:12px;text-decoration:none;white-space:nowrap}
    .mf-auth-back:hover{color:var(--forest)}
    .mf-auth-eyebrow{margin-bottom:7px}
    .mf-auth-title{margin:0;font:700 30px/1.15 Georgia,"Times New Roman",serif;color:var(--ink)}
    .mf-auth-subtitle{margin:8px 0 20px;color:var(--slate);font-size:14px}
    .st-key-auth_mode{width:100%;margin-bottom:18px}
    .st-key-auth_mode [data-testid="stSegmentedControl"]{width:100%;padding:4px;border:1px solid var(--border);border-radius:8px;background:var(--stone)}
    .st-key-auth_mode [data-testid="stSegmentedControl"] button{min-height:36px;border-radius:6px;color:var(--slate)}
    .st-key-auth_mode [data-testid="stSegmentedControl"] button[aria-pressed="true"]{background:var(--white);color:var(--forest);box-shadow:0 1px 3px rgba(28,25,23,.12)}
    .st-key-mf-auth-card [data-testid="stTextInput"] [data-baseweb="input"]{display:flex;align-items:center;min-height:44px;background:var(--white)!important;border:1px solid var(--border)!important;border-radius:7px!important;box-shadow:none!important}
    .st-key-mf-auth-card [data-testid="stTextInput"] input{min-height:42px;padding:0 12px!important;background:transparent!important;border:0!important;border-radius:7px!important;box-shadow:none!important}
    .st-key-mf-auth-card [data-testid="stTextInput"] [data-baseweb="input"] button{align-self:stretch;display:flex;align-items:center;justify-content:center;margin:0 3px 0 0;padding:0 9px!important;background:transparent!important;border:0!important;border-radius:5px!important;color:var(--slate)!important}
    .st-key-mf-auth-card [data-testid="stTextInput"] [data-baseweb="input"] button:hover{background:var(--stone)!important}
    .st-key-mf-auth-card [data-testid="stFormSubmitButton"] button,.st-key-mf-auth-card button[kind="primary"]{width:100%;min-height:46px;background:var(--forest)!important;border:1px solid var(--forest)!important;color:#FAFAF9!important;border-radius:7px!important;font-weight:600}
    .st-key-mf-auth-card [data-testid="stFormSubmitButton"] button p,.st-key-mf-auth-card button[kind="primary"] p{color:#FAFAF9!important}
    .st-key-mf-auth-card .stCaption{margin-top:-6px;color:var(--slate)}
    .st-key-mf-auth-card .stAlert,[data-testid="stAppViewBlockContainer"] .st-key-mf-auth-card [data-testid="stAlert"]{border:1px solid var(--border);border-radius:7px;background:var(--alabaster)}
    .st-key-mf-auth-card .mf-auth-divider{display:flex;align-items:center;gap:12px;margin:18px 0;color:var(--slate);font-size:12px}
    .st-key-mf-auth-card .mf-auth-divider:before,.st-key-mf-auth-card .mf-auth-divider:after{content:"";height:1px;flex:1;background:var(--border)}
    .st-key-mf-auth-card .st-key-mf-auth-demo-action{width:100%}
    .st-key-mf-auth-card .st-key-mf-auth-demo-action .stButton button{width:100%!important;min-height:44px;background:var(--white)!important;border:1px solid var(--border)!important;border-radius:7px!important;color:var(--ink)!important;font-weight:600}
    .st-key-mf-auth-card .st-key-mf-auth-demo-action .stButton button:hover{background:var(--stone)!important;border-color:var(--forest)!important;color:var(--forest)!important}
    .app-wordmark{padding:9px 0}.eyebrow,.mode-index,.preview-label,.step-number{font-family:"JetBrains Mono",monospace;font-size:11px;letter-spacing:0;text-transform:uppercase;color:var(--terracotta)}
    .hero-title{max-width:620px;margin:12px 0 20px;font-size:60px;line-height:1.02;color:var(--ink)}.hero-copy{max-width:570px;font-size:18px;line-height:1.55;color:var(--slate)}
    .stack-note{max-width:550px;margin:22px 0;padding:13px 15px;border-left:2px solid var(--forest);background:var(--stone);font-size:14px;color:var(--slate)}.stack-note b{color:var(--ink)}
    .preview-shell,.score-sample,.st-key-mf-preview-card,.st-key-mf-resume-preview{width:100%;padding:23px;background:var(--white);border:1px solid var(--border);box-shadow:0 12px 30px rgba(28,25,23,.06);border-radius:4px;box-sizing:border-box}
    .st-key-mf-preview-card [data-testid="stRadio"]{margin:10px 0 2px}
    .st-key-mf-resume-preview .preview-label{display:block;margin-bottom:10px}
    .preview-top{display:flex;align-items:center;gap:8px}.preview-label{color:var(--slate)}.live-dot{width:7px;height:7px;border-radius:50%;background:var(--forest);margin-left:auto}.preview-live{font:10px "JetBrains Mono",monospace;color:var(--slate)}
    .preview-question{margin:18px 0 12px;padding:20px;background:var(--stone);border-left:2px solid var(--forest);font:22px/1.35 Georgia,serif;color:var(--ink)}.preview-response{padding:15px;background:#F0FDF4;color:var(--slate);font-size:14px}.speaker{font:10px "JetBrains Mono",monospace;color:var(--forest)}
    .avatar-preview{display:flex;align-items:center;gap:16px;padding:16px;background:var(--stone);margin-top:16px}.avatar-orbit{display:grid;place-items:center;width:68px;height:68px;flex:0 0 68px;border:1px solid var(--forest);border-radius:50%;font:13px "JetBrains Mono",monospace;color:var(--forest)}.avatar-preview p{margin:4px 0;font-size:13px}
    .section-band{padding:42px 0 20px;margin-top:20px;border-top:1px solid var(--border)}.section-band .eyebrow{margin:0 0 8px}.section-title{font-size:39px;line-height:1.12;margin:0 0 20px}.section-title.compact{font-size:30px}.section-lead{max-width:700px;margin:-6px 0 24px;font-size:16px;line-height:1.55;color:var(--slate)}
    .step-item{height:100%;min-height:190px;padding:17px 18px 22px;border-top:1px solid var(--border);background:transparent}.step-number{color:var(--forest)}.step-item h3,.mode-panel h3,.info-panel h3{margin:15px 0 8px;font-size:21px}.step-item p,.mode-panel p,.info-panel p{font-size:14px;line-height:1.55;color:var(--slate)}
    .mode-panel,.info-panel{height:100%;padding:23px;background:var(--white);border:1px solid var(--border)}.mode-panel ul{padding-left:20px;color:var(--slate);font-size:14px;line-height:1.8}.status-line{display:flex;flex-direction:column;gap:4px;padding:12px;margin:14px 0;background:var(--stone);font-size:12px;color:var(--slate)}.status-mark{font:10px "JetBrains Mono",monospace;color:var(--forest)}
    .score-sample{margin-bottom:20px}.score-sample-header{display:flex;align-items:center;justify-content:space-between;padding-bottom:16px;border-bottom:1px solid var(--border);font:11px "JetBrains Mono",monospace;color:var(--slate)}.score-sample-header b{font:700 34px Georgia,serif;color:var(--forest)}.score-sample-header small{font:12px "JetBrains Mono",monospace;color:var(--slate)}
    .score-row,.rubric-row{margin-top:15px}.score-row>div:first-child,.rubric-row>div:first-child{display:flex;justify-content:space-between;gap:12px;font-size:13px;color:var(--ink)}.score-row b,.rubric-row b{font:12px "JetBrains Mono",monospace;color:var(--forest)}.score-track{height:7px;margin-top:7px;background:var(--stone)}.score-track i{display:block;height:100%;background:var(--forest)}
    .feedback-columns{display:grid;grid-template-columns:1fr 1fr;gap:14px}.feedback-columns>div{padding:16px;background:var(--white);border:1px solid var(--border)}.feedback-columns h3{font-size:17px;margin:0 0 10px}.feedback-columns p{font-size:13px;margin:7px 0}.download-preview{display:flex;justify-content:space-between;gap:12px;margin-top:12px;padding:14px;background:var(--stone);font:10px "JetBrains Mono",monospace;color:var(--forest)}.download-preview span{font:12px sans-serif;color:var(--slate)}
    .demo-badge{display:inline-block;padding:6px 9px;background:#FFF7ED;border:1px solid #FED7AA;color:var(--terracotta);font:10px "JetBrains Mono",monospace;letter-spacing:0}.demo-panel{border-color:#FED7AA}.architecture-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:0 24px}.architecture-grid article{padding:18px 0;border-top:1px solid var(--border)}.architecture-grid b{font-size:15px;color:var(--ink)}.architecture-grid p{font-size:13px;line-height:1.55}
    .landing-footer{width:100%;margin:30px 0 0;padding:48px 24px 24px;text-align:center;background:var(--forest);color:#fff}.landing-footer-inner{max-width:1200px;margin:0 auto;padding:0 2rem}.landing-footer .eyebrow{color:#DCFCE7}.landing-footer h2{margin:12px 0;font:48px Georgia,serif;color:#fff}.landing-footer p{color:#DCFCE7}.landing-footer-actions{display:flex;justify-content:center;align-items:center;flex-wrap:wrap;gap:.75rem;margin:22px 0 8px}.landing-footer-actions .mf-action{display:inline-flex;align-items:center;justify-content:center;min-height:40px;padding:.5rem 1rem;border:1px solid #fff;border-radius:2px;font-size:14px;line-height:1.1;text-decoration:none;white-space:nowrap;transition:background-color .15s ease,border-color .15s ease,color .15s ease}.landing-footer-actions .mf-action-primary{background:#fff;color:var(--forest)}.landing-footer-actions .mf-action-primary:hover{background:#DCFCE7;border-color:#DCFCE7;color:var(--forest)}.landing-footer-actions .mf-action-secondary{background:transparent;color:#fff}.landing-footer-actions .mf-action-secondary:hover{background:rgba(255,255,255,.12);color:#fff}.landing-footer-links{display:flex;justify-content:center;flex-wrap:wrap;gap:8px 22px;margin-top:26px;padding-top:18px;border-top:1px solid rgba(255,255,255,.2);font-size:12px}.landing-footer-links a{color:#DCFCE7;text-decoration:none}.landing-footer-links a:hover{color:#fff;text-decoration:underline}.landing-footer-meta{display:flex;justify-content:space-between;gap:16px;margin-top:16px;font-size:11px;color:#DCFCE7}
    .page-title{font-size:42px;margin:8px 0 26px}.stAlert{border-radius:2px}
    .status-pill{display:inline-flex;align-items:center;justify-content:flex-end;gap:8px;width:100%;margin-top:12px;padding:9px 12px;background:var(--white);border:1px solid var(--border);border-radius:3px;font:10px "JetBrains Mono",monospace;letter-spacing:.02em;text-transform:uppercase;color:var(--slate);box-sizing:border-box}
    .status-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#A8A29E;flex:0 0 7px}
    .status-dot.live{background:var(--forest);box-shadow:0 0 0 3px rgba(20,83,45,.14)}
    .status-dot.done{background:var(--forest)}
    .status-dot.waiting{background:#D97706}
    .st-key-video-stage{padding:14px;background:var(--white);border:1px solid var(--border);border-radius:4px;box-shadow:0 12px 30px rgba(28,25,23,.05)}
    .st-key-video-stage [data-testid="stIFrame"]{border-radius:3px;overflow:hidden}
    .st-key-video-stage .stCaption{margin-top:8px}
    .transcript-eyebrow{margin:22px 0 4px!important}
    .st-key-video-sync-panel{margin-bottom:8px}
    .st-key-video-sync-panel [data-testid="stAlert"]{border-radius:3px}
    .st-key-video-action-bar{margin:12px 0 22px;padding:14px;background:var(--stone);border:1px solid var(--border);border-radius:4px}
    .st-key-video-action-bar .stButton button{width:100%!important}
    .video-summary{padding:20px;margin-bottom:14px;background:var(--white);border:1px solid var(--border);border-radius:4px;box-shadow:0 12px 30px rgba(28,25,23,.04)}
    .video-summary-head{display:flex;align-items:center;justify-content:space-between;gap:10px;font:10px "JetBrains Mono",monospace;letter-spacing:.02em;color:var(--slate)}
    .summary-state{display:inline-flex;align-items:center;gap:6px;color:var(--forest);white-space:nowrap}
    .summary-stat{display:flex;align-items:baseline;flex-wrap:wrap;gap:8px;margin:16px 0 10px}
    .summary-stat b{font:700 40px/1 Georgia,serif;color:var(--forest)}
    .summary-stat span{font-size:12px;color:var(--slate)}
    .summary-meta{display:grid;gap:10px;margin-top:18px;padding-top:14px;border-top:1px solid var(--border)}
    .summary-meta div{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
    .summary-meta span{font:10px "JetBrains Mono",monospace;color:var(--slate)}
    .summary-meta b{font-size:13px;color:var(--ink);text-align:right}
    .transcript-head{display:flex;align-items:flex-end;justify-content:space-between;gap:14px;margin-bottom:14px}
    .transcript-head .eyebrow{margin:0 0 6px}
    .transcript-head .section-title{margin:0}
    .transcript-count{padding:5px 9px;background:var(--white);border:1px solid var(--border);font:700 13px "JetBrains Mono",monospace;color:var(--forest);white-space:nowrap}
    .transcript-list{display:grid;gap:12px}
    .turn-card{padding:18px 20px;background:var(--white);border:1px solid var(--border);border-radius:4px}
    .turn-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px}
    .turn-index{font:10px "JetBrains Mono",monospace;color:var(--terracotta)}
    .turn-source{padding:3px 7px;background:var(--stone);border:1px solid var(--border);font:10px "JetBrains Mono",monospace;text-transform:uppercase;color:var(--slate)}
    .turn-row{display:grid;gap:4px;padding-left:12px;border-left:2px solid var(--forest)}
    .turn-row.answer{margin-top:12px;border-left-color:#86EFAC}
    .turn-speaker{font:10px "JetBrains Mono",monospace;text-transform:uppercase;color:var(--slate)}
    .turn-row p{margin:0;font-size:15px;line-height:1.55;color:var(--ink)}
    .turn-row.answer p{color:var(--slate)}
    .transcript-empty{padding:22px;background:var(--white);border:1px dashed #D6D3D1;border-radius:4px}
    .transcript-empty b{display:block;margin-bottom:5px;font-size:15px;color:var(--ink)}
    .transcript-empty p{margin:0;font-size:14px;line-height:1.55}
    @media(max-width:1050px){.landing-links{gap:7px}.landing-links a{font-size:10px}.mf-nav{gap:1rem}.mf-nav-links{gap:1rem}}
    @media(max-width:850px){.anchor-links{gap:10px}.anchor-links a{font-size:11px}.hero-title{font-size:46px}.architecture-grid{grid-template-columns:repeat(2,1fr)}}
    @media(max-width:850px){[data-testid="stAppViewBlockContainer"]:has(#top)>div{padding-left:1.25rem;padding-right:1.25rem}.mf-nav{overflow-x:auto;justify-content:flex-start}.mf-nav-links{flex:0 0 auto}.landing-footer-inner{padding:0 1.25rem}.landing-footer-actions{flex-direction:column;gap:.6rem}.landing-footer-links{gap:8px 14px}.landing-footer-meta{flex-direction:column;align-items:center}}
    @media(max-width:620px){.block-container,.stApp .main .block-container,section.main>div.block-container,[data-testid="stAppViewBlockContainer"]{padding-left:1rem!important;padding-right:1rem!important}[data-testid="stAppViewBlockContainer"]:has(#top)>div{padding-left:1rem;padding-right:1rem}.landing-footer-inner{padding:0 1rem}.mf-nav{gap:1rem}.mf-nav-brand{font-size:14px}.mf-nav-links{gap:1rem}.mf-nav-links a{font-size:10px}.mf-nav-actions{gap:.5rem}.mf-nav .mf-action{padding:.45rem .65rem;font-size:12px}.mf-hero-actions{gap:.5rem}.mf-hero-actions .mf-action{padding:.5rem .75rem;font-size:13px}.hero-title{font-size:40px}.section-title{font-size:31px}.architecture-grid{grid-template-columns:1fr}.feedback-columns{grid-template-columns:1fr}.landing-footer h2{font-size:36px}}
    </style>
    """, unsafe_allow_html=True)
