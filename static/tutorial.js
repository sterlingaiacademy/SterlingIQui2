/* The Tutorial button: a step-by-step guide to the page you are on.
   Each step points at the real control, and the page stays usable, so a teacher can do the step and press Next.
   A step is [target, title, text, {open, onlyIf}]:
     target  CSS selector; with commas, the first one on screen in the order written. Not on screen = the card
             sits in the middle, so write text that also makes sense before the control appears.
     open    a <details> to open while the step shows
     onlyIf  leave the step out unless this is on screen (tabs, optional cards)
     via     a button that brings the target on screen; only pressed going forward, and never once
             something has been typed, so it cannot lose work
   TOURS is keyed by the page id given to site_nav(); sign-in pages use "auth". */
(function () {
  "use strict";

  var ASK = ".ask-bar .ask-box";
  var EXAMPLE = [".try-example-btn", "See it filled in first", "Not sure what to type? This fills the form with a sample. Click it again for a different subject."];

  var TOURS = {
    home: [
      [".ask-bar .ask-row", "Start by saying what you need", "Type it the way you would ask a colleague, like “unit 2 marketing question paper, 20 marks”. Press Go and the right tool opens with the details filled in."],
      [".site-menu", "Every tool is on this line", "It follows your week: plan, prepare, teach, then assess. The numbers show the order. Point at a stop, or tap it, and pick a picture."],
      [".site-search", "Jump anywhere", "Search for a tool or type a request from any page. On a computer, Ctrl K opens it too."],
      [".site-menu [data-cat=plan]", "New here? Add your syllabus first", "Save it once in My Syllabus and the other tools can fill in your units and course outcomes."],
      ["#pickUp", "Not sure what comes next?", "This card shows the next step after your latest work, and opens it with the details filled in."],
      ["#recentSection", "Pick up where you left off", "Your latest work shows here. Open one to carry on."],
      [".site-display-btn", "Make it comfortable to read", "Change the text size, or switch between light and dark."]
    ],
    syllabus: [
      ["#sylAddTop", "Add your syllabus", "Click here to begin. You only do this once for each subject.", { onlyIf: "#sylLibraryView" }],
      ["#sylAddView .syl-card", "Upload it or paste it", "Choose a PDF, Word or text file, or paste the text. Then click Read my syllabus and it is split into units for you.", { via: "#sylAddTop" }],
      ["#sylUnitsEdit", "Check the units", "Look through the units and topics. Click a topic to change it, or type a new one and press Enter.", { via: "#sylBlankBtn" }],
      ["#sylCoEdit", "Check the course outcomes", "Question papers and class packs use these, so make sure they match your official ones."],
      ["#sylSaveBtn", "Save it", "Click Save syllabus. It then shows under Your syllabi, and the other tools can suggest its units and topics."],
      ["#sylDetailView .syl-tabs, #sylLibrary", "Use it through the semester", "Open a saved syllabus to see its units, semester plan and outcomes. Tick topics as you teach them to track how much is done.", { via: "#sylCancelEdit" }],
      ["#sylSearch", "Find a topic later", "Search all your syllabi at once, for example “segmentation”."]
    ],
    references: [
      ["#refForm", "Search for a topic", "Type a topic, like “market segmentation in India”, and press Search."],
      ["#refExamples", "Or try one of these", "Click a ready-made search now, and the next steps will point at real results.", { onlyIf: "#refExamples" }],
      ["#refResults .ref-tabs", "Choose the kind of reading", "Results come in three tabs: research papers, background reading and a web overview."],
      [".ref-filters", "Narrow the papers down", "Keep only the last 10 years, or only papers that are free to read. You can also change the sort order."],
      ["#refPapers [data-cite]", "Cite a paper", "Each result has a Cite button that gives you the reference to copy, and a button to add it to your reading list."],
      ["#refList, #refFab", "Build a reading list", "Papers you add collect here. Pick APA, Harvard, MLA or IEEE, then copy the list or download it."],
      ["#refSave", "Keep the list", "Save to My Work stores the list in your account so you can open it again."]
    ],
    classpack: [
      [ASK, "Quick way: describe the class", "Type something like “class on segmentation for MBA, 60 min”. The form below fills in, and if nothing is missing the pack is made straight away."],
      EXAMPLE,
      ["#cpSubject", "Subject", "Or fill the form yourself. Start with the subject."],
      ["#cpTopic", "Topic", "Keep it to what you can teach in one class."],
      ["#cpDuration", "Length of the class", "The lesson plan is timed to fit these minutes."],
      ["#packForm .more-options", "Optional details", "Set the programme, add course outcomes, or turn Indian examples on and off.", { open: "#packForm .more-options" }],
      ["#cpSubmitBtn", "Make the pack", "Click Generate class pack and wait while all four parts are written."],
      [".pack-tabs", "Read it through", "Switch between the lesson plan, the slides and script, and the exit quiz. Check them before class."],
      [".pack-downloads", "Download what you need", "Lesson plan in Word, slides in PowerPoint, script and quiz as PDFs. These buttons switch on when the pack is ready."]
    ],
    ppt: [
      [ASK, "Quick way: describe the slides", "Type something like “slides on segmentation with Indian examples”. The form below fills in, and if nothing is missing the slides are made straight away."],
      EXAMPLE,
      ["#subjectInput", "Subject", "Or fill the form yourself. Start with the subject."],
      ["#topicInput", "Topic", "What this class is about."],
      ["#promptInput", "Anything special?", "Optional. Ask for a number of slides, a company to use or a group activity."],
      ["#pptForm .more-options", "Class settings", "Set the programme and length, and tick what the deck should include.", { open: "#pptForm .more-options" }],
      ["#generateDeckBtn", "Make the slides", "Click Generate slides. If you would rather talk it over first, Plan with AI first asks you a few questions before building."],
      ["#followupForm", "Ask for changes", "When the deck appears, type what to change, like “add a case on Blinkit”, and press Send."],
      ["#dlPptxBtn", "Download", "Get the slides as PowerPoint. The button next to it gives you the teaching script as a PDF."]
    ],
    platform: [
      [ASK, "Quick way: say what you need", "Type something like “case study on Zomato for marketing” and press Ask."],
      EXAMPLE,
      [".ctx-main", "Tell it about your class", "Set the programme, subject and topic so the answer suits your students."],
      ["#agentList", "Choose the kind of help", "Pick a case study, class activity, assignment, lesson plan, maths problem or literature review. Leave it on Anything if you are not sure."],
      [".rag-box", "Use your own notes", "Optional. Upload a PDF or text file here and the answers can draw on it.", { open: ".rag-box" }],
      ["#platForm", "Type your request", "Press Run to get an answer. Use the same box again to ask for changes."],
      [".plat-actions", "Use the result", "Present shows it in large text for the projector. You can also copy it, download it, or turn it into a question paper."]
    ],
    cia: [
      [ASK, "Quick way: describe the paper", "Type something like “unit 2 marketing question paper, 20 marks”. The form below fills in, and you are told what is still missing."],
      EXAMPLE,
      ["#courseInput", "Course name", "Or fill the form yourself. If your syllabus is saved, pick from the suggestions."],
      ["#unitInput", "Unit or topic", "What the test covers."],
      ["#cosInput", "Course outcomes", "One on each line, starting CO1, CO2. Every question is matched to one of these."],
      ["#marksInput", "Marks and time", "Enter the total marks, then the duration in minutes beside it."],
      ["#formatInput", "Question pattern", "Say how the marks are split, like “5 questions of 2 marks + 1 case of 10 marks”. It should add up to the total."],
      ["#ciaForm .more-options", "Optional details", "Add your department line or syllabus notes, or ask for the student paper only.", { open: "#ciaForm .more-options" }],
      ["#generateBtn", "Make the paper", "Click Generate paper. The paper and its answer key appear in the next panel."],
      ["#followupForm", "Ask for changes", "Type what to change, like “make question 3 easier” or “give me an alternate set”, and press Send."],
      [".cia-toolbar-actions", "Check it, then download", "Read every question first. PDF puts the answer key on its own page. Word gives the paper only, and Word (with key) adds the key for you."]
    ],
    evaluator: [
      [".eval-mode", "One student or the whole class?", "Choose One student to mark a single answer sheet, or Whole class to mark many together."],
      EXAMPLE,
      ["#subjectInput", "Subject and total marks", "Enter both, so the marks are given out of the right total."],
      ["#qPaperInput", "Question paper", "Paste the questions, with the marks for each."],
      ["#rubricInput", "Answer key", "Paste the model answers or marking scheme. The clearer the key, the fairer the marking."],
      ["#answerSheetInput", "The student's answers", "Paste typed answers here, or add photos of the sheet just below.", { onlyIf: "#answerSheetInput" }],
      ["#classPanel", "Add the answer sheets", "Add photos, or paste typed answers with ### and the name before each student.", { onlyIf: "#classPanel" }],
      ["#evalForm .more-options", "Marking style", "Optional. Choose how strict the marking should be.", { open: "#evalForm .more-options" }],
      ["#evaluateBtn", "Start marking", "Click here and wait for the report. Larger classes take longer."],
      ["#evalThread, #classView", "Check the marks yourself", "Read the reason given for each mark. Anything marked CHECK needs your decision."],
      ["#followupForm", "Adjust a mark", "Type something like “give 1 more mark for Q2” and press Send."],
      [".eval-output-toolbar", "Save and move on", "Copy the feedback or download the report. Next student keeps the questions and key, and the Excel register lists everyone you have marked."]
    ],
    feedback: [
      [ASK, "Quick way: describe it", "Type something like “feedback on marketing assignment, 150 words”. You still add the rubric and the answer below."],
      EXAMPLE,
      ["#draftForm #rubricInput", "Add your rubric", "One point on each line: C1, C2, C3. No rubric yet? Make one in Rubric Builder and send it here."],
      ["#studentAnswerInput", "Add the student's answer", "Paste the text here."],
      [".fb-upload-box", "Handwritten work?", "Upload clear photos of the pages instead of typing."],
      ["#draftForm .more-options", "Optional details", "Add a roll number, or set how long the comments should be.", { open: "#draftForm .more-options" }],
      ["#draftSubmitBtn", "Get the draft", "Click Draft feedback. You get a comment for each rubric point, with no marks."],
      ["#followupForm", "Make it sound like you", "Ask for changes, like “shorter” or “more encouraging”, and press Send."],
      [".fb-toolbar-actions", "Share it", "Copy the feedback, or download it as PDF or Word."]
    ],
    rubric: [
      [".rub-box", "What are students submitting?", "Type it in one line, like “marketing plan presentation, 20 marks, 4 levels”."],
      ["#rubMore", "Set the size", "Optional. Change the total marks, the number of levels and the number of criteria.", { open: "#rubMore" }],
      ["#rubBrief", "Paste the brief", "Optional. With the assignment brief, the criteria match what you asked students to do."],
      ["#rubMakeBtn", "Make the rubric", "Click here. The table appears below."],
      ["#rubOut table, #rubOut", "Edit it in place", "Click any box in the table to change the words or marks. You can add or remove criteria and levels."],
      ["#rubRefineForm", "Or ask for a change", "Type something like “simpler language”, or click a suggestion under the box."],
      [".rub-out-head + .rub-actions, #rubUseBtn", "Use it", "Download it, or click Use in Assignment Feedback to start giving comments with it."]
    ],
    simulator: [
      [".sim-tabs", "Pick an activity", "There are three. Choose one, then press Next and this guide follows your choice."],
      ["#simProjectorBtn", "On the projector?", "Projector view makes the numbers bigger so the back row can read them."],
      ["#teamName", "Name the team", "Enter the first team's name.", { onlyIf: "#simSeg" }],
      ["#segSelect", "Let the team decide", "The team picks a customer segment, then a marketing channel and a budget.", { onlyIf: "#simSeg" }],
      ["#kpiProfit", "Watch the result", "The numbers change as they choose. Ask the team why.", { onlyIf: "#simSeg" }],
      ["#recordTeamBtn", "Record the score", "This adds the team to the leaderboard. Change the name and let the next team play.", { onlyIf: "#simSeg" }],
      ["#bePrice", "Move the sliders", "Change the price, costs and expected sales. Let students guess what will happen first.", { onlyIf: "#simBe" }],
      ["#beUnits", "Find the break-even point", "This is how many units must be sold to cover the costs.", { onlyIf: "#simBe" }],
      ["#cvpSvg", "Read the chart", "The lines cross at break-even. Beyond that point the business makes a profit.", { onlyIf: "#simBe" }],
      ["#mxA", "Set the production plan", "Choose how many units of A and B to make, then edit the materials table below.", { onlyIf: "#simMx" }],
      ["#mxWork", "Follow the working", "The matrix multiplication is shown step by step with your numbers.", { onlyIf: "#simMx" }],
      ["#mxSteel", "See what to buy", "These boxes show the materials needed, the cost and any shortfall.", { onlyIf: "#simMx" }]
    ],
    explorer: [
      ["#chatForm", "Ask about a maths topic", "Type a topic, like “matrices”, and press Ask. The microphone lets you speak instead."],
      [".pill-suggestions", "Or start with one of these", "Click a topic now, and the next steps will point at the real thing.", { onlyIf: ".pill-suggestions" }],
      ["#openDrawerBtn", "Browse all the topics", "Topics lists everything that is built in."],
      [".visual-canvas-wrap", "Watch the live picture", "Every topic opens with a moving graph. Pause or replay it while you explain."],
      [".app-row", "Show where it is used", "Below the graph are real business uses. Click one to open the case and its maths."],
      ["#voiceToggleBtn", "Have it read aloud", "Turn on Voice and explanations are spoken for the class."]
    ],
    mywork: [
      ["#mwList", "Everything you made is here", "Papers, class packs, slides and feedback are saved here as you make them, newest first. A reading list is here once you save it."],
      ["#mwSearch", "Find something", "Type part of the title, the subject or a student's name."],
      ["#mwChips", "Show one kind only", "Click a tool's name to see only what you made with it."],
      ["#mwList .mw-btn.primary", "Open it again", "Open takes you back to the tool with your work loaded, so you can change it or download it again."],
      ["#mwList .mw-btn.danger", "Delete what you don't need", "Delete removes that one item."]
    ],
    setup: [
      ["#pTeacher", "Check your name", "It appears in your account, and the home page greets you with it. Pick your department too."],
      ["#pDefault", "Programme you teach most", "The tools start with this one chosen, so you don't have to set it each time."],
      [".ex-themes", "Choose how files look", "Pick the page size and a slide theme here."],
      ["#exFooter", "Footer and watermark", "Optional. Add a line at the foot of each page, or a watermark such as Draft."],
      [".ex-preview", "See it before you save", "The preview changes as you choose."],
      [".setup .btn-primary", "Save", "Click Save my settings. Nothing changes until you do."]
    ],
    admin: [
      [".adm-tabs", "Four sections", "Teachers, departments and subjects, college settings, and recent activity. Open a tab and press Tutorial again to get help with it."],
      ["#signupLink", "Bring your teachers in", "Copy this link and send it to them. Your college code is already in it.", { onlyIf: "#signupLink" }],
      ["input[name=email]", "Or invite one person", "Enter their email, choose a role and click Send invitation.", { onlyIf: "#signupLink" }],
      [".adm-table", "Manage people", "Change someone's role here, or switch off an account when they leave.", { onlyIf: "#signupLink" }],
      ["input[placeholder*='Commerce']", "1. Add departments", "Begin with departments, because programmes can belong to one.", { onlyIf: "input[placeholder*='Commerce']" }],
      ["input[placeholder*='B.Com']", "2. Add programmes", "Such as MBA or B.Com. Subjects need a programme.", { onlyIf: "input[placeholder*='B.Com']" }],
      ["input[placeholder*='Financial Accounting']", "3. Add subjects", "Enter the subject, choose its programme, and pick who teaches it.", { onlyIf: "input[placeholder*='Financial Accounting']" }],
      ["input[name=allowed_email_domains]", "Control who can sign up", "Optional. Enter your college's email domain so only those addresses can join.", { onlyIf: "input[name=allowed_email_domains]" }],
      [".adm-checks", "Choose the tools", "Untick a tool to hide it from your teachers, then click Save college settings.", { onlyIf: ".adm-checks" }],
      ["#lhDrop", "Add your letterhead", "Upload the college logo, add a line under the name and pick a colour. Teachers' downloads use it.", { onlyIf: "#lhDrop" }],
      ["#lhPaper", "Check the preview", "This is how the top of a page will look. Click Save letterhead when it's right.", { onlyIf: "#lhPaper" }]
    ],
    "platform-admin": [
      ["input[name=name]", "Add a college", "Enter the college's full name."],
      ["input[name=admin_email]", "Choose its admin", "This person gets an invitation and runs the college's account."],
      ["input[name=allowed_email_domains]", "Limit sign-ups", "Optional. Only addresses from these domains can join."],
      [".adm-form button[type=submit]", "Create it", "Click Create college."],
      [".adm-table", "Look after colleges", "Pause a college, switch it back on, or invite another admin from this table."]
    ],
    auth: [
      [".auth-tabs, [role=tablist]", "Email or mobile?", "Choose which one you want to use.", { onlyIf: "[data-method-tab]" }],
      ["input[name=join_code]", "College join code", "Your college admin gives you this code. It links your account to your college.", { onlyIf: "input[name=join_code]" }],
      ["input[name=full_name]", "Your name", "Type it the way you want it to appear.", { onlyIf: "input[name=full_name]" }],
      [".auth-card input[name=email], .auth-card input[name=login]", "Your email", "Use the email address for your account.", { onlyIf: ".auth-card input[name=email], .auth-card input[name=login]" }],
      [".auth-card input[name=phone]", "Your mobile number", "Pick the country code and type the rest of the number. A code may be sent to this phone.", { onlyIf: ".auth-card input[name=phone]" }],
      ["input[name=otp]", "Enter the code", "Type the digits from the message. If nothing arrives, wait for the countdown and send it again.", { onlyIf: "input[name=otp]" }],
      ["input[name=current_password]", "Your current password", "This confirms it's you.", { onlyIf: "input[name=current_password]" }],
      [".auth-card input[name=password]", "Password", "Use Show to check what you typed. A new password needs at least 8 characters, with letters and a number.", { onlyIf: ".auth-card input[name=password]" }],
      ["input[name=confirm_password]", "Type it again", "The line underneath tells you when both match.", { onlyIf: "input[name=confirm_password]" }],
      [".auth-card a[href*=forgot]:not([data-method-tab])", "Forgot your password?", "Click here to set a new one.", { onlyIf: ".auth-card a[href*=forgot]:not([data-method-tab])" }],
      [".auth-card .auth-btn", "Finish", "Click this button when everything is filled in.", { onlyIf: ".auth-card .auth-btn" }]
    ]
  };

  var button = document.querySelector("[data-tutorial]");
  var tour = button && TOURS[button.getAttribute("data-tutorial")];
  if (!tour) return;

  function onScreen(el) {
    if (!el || (el.checkVisibility && !el.checkVisibility({ visibilityProperty: true }))) return false;
    var r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.right > 0 && r.left < window.innerWidth;   // a closed phone menu sits off to the left
  }
  function find(selector) {
    var parts = selector.split(/,\s*/);
    for (var i = 0; i < parts.length; i++) {
      var all = document.querySelectorAll(parts[i]);
      for (var j = 0; j < all.length; j++) if (onScreen(all[j])) return all[j];
    }
    return null;
  }
  function steps() { return tour.filter(function (s) { return !s[3] || !s[3].onlyIf || find(s[3].onlyIf); }); }

  if (!steps().length) return;   // a sign-in page with nothing to fill in
  button.hidden = false;

  // Point at a text box together with its label.
  function around(el) {
    return (el && /^(input|textarea|select)$/i.test(el.tagName) && el.closest("[class$='-field'], .field, label")) || el;
  }

  var ring, card, step, seen, target, opened, frame, settling;
  var touched, viaUsed;   // the teacher has typed something; a "via" button was pressed for them
  function onInput() { touched = true; }

  function build() {
    ring = document.createElement("div");
    ring.className = "tut-ring";
    card = document.createElement("section");
    card.className = "tut-card";
    card.tabIndex = -1;
    card.setAttribute("role", "dialog");
    card.setAttribute("aria-labelledby", "tutTitle");
    card.setAttribute("aria-describedby", "tutText");
    card.innerHTML =
      '<button class="tut-close" type="button" aria-label="Close the tutorial">&times;</button>' +
      '<div class="tut-body">' +
      '<div><p class="tut-count"></p><h2 id="tutTitle"></h2><p id="tutText"></p>' +
      '<p class="tut-later">This part isn\'t on the page yet. It shows up once you get there.</p></div></div>' +
      '<div class="tut-bar" aria-hidden="true"><i></i></div>' +
      '<div class="tut-nav"><button class="tut-back" type="button">Back</button><button class="tut-next" type="button">Next</button></div>';
    card.querySelector(".tut-close").addEventListener("click", stop);
    card.querySelector(".tut-back").addEventListener("click", function () { move(-1); });
    card.querySelector(".tut-next").addEventListener("click", function () { move(1); });
  }

  function start() {
    if (!card) build();
    document.body.append(ring, card);
    document.addEventListener("keydown", onKey);
    document.addEventListener("input", onInput);
    document.addEventListener("change", onInput);
    touched = viaUsed = false;
    seen = [];
    // Begin at the first thing on screen: opening this while editing a syllabus starts at the editor.
    var list = steps();
    show(list.filter(function (s) { return find(s[0]); })[0] || list[0]);
    frame = requestAnimationFrame(follow);
  }

  function stop() {
    cancelAnimationFrame(frame);
    document.removeEventListener("keydown", onKey);
    document.removeEventListener("input", onInput);
    document.removeEventListener("change", onInput);
    var blank = viaUsed && !touched && find("#sylCancelEdit");   // close the empty syllabus form the guide opened
    if (blank) blank.click();
    closeDetails();
    ring.remove();
    card.remove();
    button.focus();
  }

  function closeDetails() { if (opened) opened.open = false; opened = null; }

  function move(by) {
    // Walk the full tour, because the current step may have dropped out of steps() since it was shown.
    var list = steps(), i = tour.indexOf(step) + by;
    while (tour[i] && list.indexOf(tour[i]) === -1) i += by;
    if (!tour[i]) { if (by > 0) stop(); return; }
    var via = by > 0 && tour[i][3] && tour[i][3].via;
    if (via && !touched && !find(tour[i][0]) && find(via)) { find(via).click(); viaUsed = true; }
    show(tour[i]);
  }

  function show(s) {
    step = s;
    closeDetails();
    var details = s[3] && s[3].open && document.querySelector(s[3].open);
    if (details && !details.open) { details.open = true; opened = details; }
    if (seen.indexOf(s) === -1) seen.push(s);
    var list = steps(), last = list[list.length - 1] === s;
    list = tour.filter(function (t) { return seen.indexOf(t) !== -1 || list.indexOf(t) !== -1; });   // steps already shown still count
    var at = list.indexOf(s);
    card.querySelector(".tut-count").textContent = "Step " + (at + 1) + " of " + list.length;
    card.querySelector("h2").textContent = s[1];
    card.querySelector("#tutText").textContent = s[2];
    card.querySelector(".tut-bar i").style.width = (at + 1) / list.length * 100 + "%";
    card.querySelector(".tut-back").disabled = at === 0;
    card.querySelector(".tut-next").textContent = last ? "Done" : "Next";
    target = around(find(s[0]));
    reveal();
    settling = Date.now() + 900;   // opening a section can move the page under us
    setTimeout(function () { if (card.isConnected && step === s) { reveal(); if (viaUsed && !touched) card.focus({ preventScroll: true }); } }, 450);   // after the page has settled
    ring.classList.add("is-moving");
    setTimeout(function () { ring.classList.remove("is-moving"); }, 260);
    card.focus({ preventScroll: true });
  }

  function reveal() {
    if (!target) return;
    var r = target.getBoundingClientRect(), H = window.innerHeight;
    if (r.top > 60 && r.bottom < H - 8 || r.top > 60 && r.top < H * 0.2 || target.closest(".site-topbar, .site-nav")) return;   // already in view
    target.classList.add("tut-target");   // leaves room for the top bar
    var roomy = window.innerWidth > 640 && r.height < H * 0.35;
    target.scrollIntoView({ block: roomy ? "center" : "start", behavior: "instant" });
    target.classList.remove("tut-target");
  }

  // Runs every frame while the guide is open, so the ring and card stay with the control through
  // scrolling, resizing, and results arriving.
  function follow() {
    frame = requestAnimationFrame(follow);
    if (step[3] && step[3].onlyIf && !find(step[3].onlyIf)) { move(1); return; }   // they did it: the suggestions are gone
    var now = around(find(step[0]));
    if (now !== target) { target = now; reveal(); }
    var z = window.uiSize(), W = window.innerWidth / z, H = window.innerHeight / z, gap = 14, pad = 6;
    var w = card.offsetWidth, h = card.offsetHeight;
    card.classList.toggle("is-centred", !target);
    if (!target) {
      place(ring, W / 2, H / 2, 0, 0);
      place(card, (W - w) / 2, (H - h) / 2);
      return;
    }
    var r = target.getBoundingClientRect();
    if (Date.now() < settling && (r.bottom < 60 || r.top > window.innerHeight)) { reveal(); r = target.getBoundingClientRect(); }
    var l = Math.max(4, r.left / z - pad), t = Math.max(4, r.top / z - pad);
    var rt = Math.min(W - 4, r.right / z + pad), b = Math.min(H - 4, r.bottom / z + pad);
    place(ring, l, t, Math.max(0, rt - l), Math.max(0, b - t));
    var x = Math.min(Math.max(10, l), W - w - 10), y = Math.min(Math.max(10, t), H - h - 10);
    if (b + gap + h <= H - 8) y = b + gap;
    else if (t - gap - h >= 8) y = t - gap - h;
    else if (rt + gap + w <= W - 8) x = rt + gap;
    else if (l - gap - w >= 8) x = l - gap - w;
    else { x = W - w - 10; y = H - h - 10; }   // a control that fills the screen: sit in its corner
    place(card, x, y);
  }

  function place(el, x, y, w, h) {
    el.style.left = x + "px";
    el.style.top = y + "px";
    if (w !== undefined) { el.style.width = w + "px"; el.style.height = h + "px"; }
  }

  function onKey(e) {
    if (e.key === "Escape") { stop(); return; }
    if (/^(input|textarea|select)$/i.test(e.target.tagName) || e.target.isContentEditable) return;
    if (e.key === "ArrowRight") move(1);
    else if (e.key === "ArrowLeft") move(-1);
  }

  button.addEventListener("click", function () { if (card && card.isConnected) stop(); else start(); });
})();
