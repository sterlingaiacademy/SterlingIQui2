/* "Try an example": fills a tool's form with realistic sample data from different
   disciplines, so a teacher (or a demo audience) can see the tool work in one click.
   Any page header with data-examples="<tool>" gets the button. Each click fills the next example. */
(function () {
  const EXAMPLES = {
    cia: [
      { label: "Marketing (MBA)", fields: {
        courseInput: "Marketing Management", unitInput: "Unit 2: Segmentation, Targeting and Positioning",
        cosInput: "CO1: Explain the bases of market segmentation\nCO2: Apply targeting strategies to Indian consumer markets\nCO3: Evaluate a brand's positioning",
        marksInput: "20", durationInput: "45",
        formatInput: "5 short questions of 2 marks each + 1 case question of 10 marks split into sub-parts",
        notesInput: "Bases of segmentation (geographic, demographic, psychographic, behavioural); targeting strategies (undifferentiated, differentiated, concentrated, micro); positioning statements and perceptual maps." } },
      { label: "Financial Accounting (B.Com)", fields: {
        courseInput: "Financial Accounting", unitInput: "Unit 3: Depreciation Accounting",
        cosInput: "CO1: Explain the need for depreciation\nCO2: Calculate depreciation using the straight line and written down value methods\nCO3: Prepare the asset account",
        marksInput: "25", durationInput: "60",
        formatInput: "5 MCQs of 1 mark each + 2 short answers of 5 marks each + 1 numerical problem of 10 marks",
        notesInput: "Meaning and causes of depreciation; straight line method; written down value method; change of method; asset and depreciation accounts." } },
      { label: "Data Structures (BCA)", fields: {
        courseInput: "Data Structures using C", unitInput: "Unit 2: Stacks and Queues",
        cosInput: "CO1: Describe stack and queue operations\nCO2: Trace push, pop, enqueue and dequeue on given data\nCO3: Apply a stack to evaluate a postfix expression",
        marksInput: "20", durationInput: "45",
        formatInput: "4 short questions of 2 marks each + 2 questions of 6 marks each (one code-tracing, one application)",
        notesInput: "Stack ADT, array implementation, overflow and underflow; queue and circular queue; infix to postfix conversion; postfix evaluation." } },
    ],
    evaluator: [
      { label: "Economics answer (BBA)", fields: {
        subjectInput: "Business Economics", studentInput: "Roll 21BBA014", evalMarksInput: "10",
        qPaperInput: "Q1. Define price elasticity of demand. (2 marks)\nQ2. A pizza shop raises its price from ₹200 to ₹250 and sales fall from 100 to 70 a day. Calculate the price elasticity of demand and say whether demand is elastic. (4 marks)\nQ3. Give two factors that make demand for a product more elastic, with an example of each. (4 marks)",
        rubricInput: "Q1: percentage change in quantity demanded ÷ percentage change in price (2).\nQ2: %ΔQ = -30%, %ΔP = 25% (2); PED = -1.2, elastic because |PED| > 1 (2).\nQ3: any two of: close substitutes, luxury good, large share of income, long time period (2 each, 1 for the factor and 1 for a fitting example).",
        answerSheetInput: "Q1. Price elasticity of demand shows how much demand changes when price changes.\nQ2. Change in quantity = 30/100 = 30%. Change in price = 50/200 = 25%. PED = 30/25 = 1.2 so demand is elastic.\nQ3. 1) Substitutes – if Domino's raises price people go to Pizza Hut. 2) Necessity goods like salt have inelastic demand." } },
      { label: "Programming answer (BCA)", fields: {
        subjectInput: "Programming in C", studentInput: "Roll 22BCA031", evalMarksInput: "10",
        qPaperInput: "Q1. What is the difference between a while loop and a do-while loop? (3 marks)\nQ2. Write a C program to find the sum of digits of a number. (5 marks)\nQ3. What is the output of: int x = 5; printf(\"%d\", x++ + ++x); Explain. (2 marks)",
        rubricInput: "Q1: while checks the condition first (1); do-while runs the body at least once (1); a correct example or syntax (1).\nQ2: reads the number (1); loop with % 10 to get the digit (2); adds to sum and divides by 10 (1); prints the result (1).\nQ3: undefined behaviour in C, because x is modified twice without a sequence point (2). Accept 12 with this explanation for 1 mark.",
        answerSheetInput: "Q1. while loop checks condition before running. do while runs once then checks.\nQ2. #include<stdio.h>\nint main(){ int n,s=0; scanf(\"%d\",&n); while(n>0){ s=s+n%10; n=n/10;} printf(\"%d\",s); }\nQ3. Output is 12 because x++ gives 5 and ++x gives 7." } },
    ],
    feedback: [
      { label: "Marketing assignment", fields: {
        rollInput: "21MBA007", wordLimitInput: "150",
        rubricInput: "C1: Names a clear target segment\nC2: Gives evidence of customer need\nC3: Suggests one practical marketing action",
        studentAnswerInput: "Our product is a reusable steel water bottle with a filter. Many people buy plastic bottles every day which is bad for the environment. We will sell it online and in shops. It is good for everyone who drinks water." } },
      { label: "Environmental Science report", fields: {
        rollInput: "23BSC112", wordLimitInput: "120",
        rubricInput: "C1: States the problem with local data\nC2: Explains the cause correctly\nC3: Proposes a realistic solution",
        studentAnswerInput: "Our college canteen throws away about 40 kg of food every week (we weighed it for 5 days). The main reason is that the canteen cooks the same amount every day even when attendance is low on Saturdays. Students should eat less." } },
    ],
    ppt: [
      { label: "Consumer Behaviour (MBA)", fields: {
        subjectInput: "Consumer Behaviour", topicInput: "Maslow's hierarchy of needs and buying decisions", durationInput: "60",
        promptInput: "Include one Indian brand example for each level and a short class activity." } },
      { label: "Cost Accounting (B.Com)", fields: {
        subjectInput: "Cost Accounting", topicInput: "Marginal costing and break-even analysis", durationInput: "60",
        promptInput: "Include one worked numerical example with ₹ figures and a 5-minute practice problem." } },
      { label: "Cloud Computing (BCA)", fields: {
        subjectInput: "Cloud Computing", topicInput: "IaaS, PaaS and SaaS service models", durationInput: "50",
        promptInput: "Use everyday examples students know (Gmail, Google Drive, AWS) and end with a quick quiz." } },
    ],
    classpack: [
      { label: "Retail Management", fields: {
        cpSubject: "Retail Management", cpTopic: "Visual merchandising and store layout", cpDuration: "60",
        cpCos: "CO2: Apply visual merchandising principles to a retail store" } },
      { label: "Business Statistics (BBA)", fields: {
        cpSubject: "Business Statistics", cpTopic: "Measures of central tendency: mean, median and mode", cpDuration: "60",
        cpCos: "CO1: Calculate and interpret mean, median and mode for business data" } },
      { label: "Database Systems (BCA)", fields: {
        cpSubject: "Database Management Systems", cpTopic: "Normalisation: 1NF, 2NF and 3NF", cpDuration: "50",
        cpCos: "CO3: Normalise a relation up to third normal form" } },
    ],
    platform: [
      { label: "Case study for Strategy", fields: {
        subjInput: "Strategic Management", unitInput: "Unit 3", topicInput: "Blue ocean strategy", durationInput: "60", classSizeInput: "60",
        platInput: "Find a case study of an Indian company that used a blue ocean strategy, with discussion questions." } },
      { label: "Maths problem (Operations Research)", fields: {
        subjInput: "Operations Research", unitInput: "Unit 2", topicInput: "Linear programming", durationInput: "60", classSizeInput: "",
        platInput: "A furniture maker makes tables (profit ₹400) and chairs (profit ₹300). A table needs 4 hours of carpentry and 2 hours of polishing; a chair needs 3 hours of carpentry and 1 hour of polishing. There are 240 carpentry hours and 100 polishing hours. How many of each should be made to maximise profit? Solve step by step." } },
      { label: "Class activity for HR", fields: {
        subjInput: "Human Resource Management", unitInput: "Unit 4", topicInput: "Performance appraisal", durationInput: "45", classSizeInput: "40",
        platInput: "Design a role-play activity on giving appraisal feedback to an under-performing employee." } },
    ],
  };

  function setValue(el, value) {
    if (el.type === "checkbox") el.checked = Boolean(value);
    else if (el.tagName === "SELECT" && !Array.from(el.options).some((o) => o.value === value)) {
      const opt = document.createElement("option");
      opt.value = value; opt.textContent = value; el.appendChild(opt); el.value = value;
    } else el.value = value;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function attach(host) {
    const list = EXAMPLES[host.dataset.examples];
    if (!list || host.querySelector(".try-example")) return;
    let next = 0;
    const row = document.createElement("div");
    row.className = "try-example";
    row.innerHTML = '<button type="button" class="try-example-btn" title="Fill the form with a sample, to see how this tool works">' +
      '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.9 5.8H20l-4.9 3.6 1.9 5.8L12 14.6 7 18.2l1.9-5.8L4 8.8h6.1z"/></svg>' +
      "<span>Try an example</span></button>" +
      '<span class="try-example-note" role="status" aria-live="polite"></span>';
    host.appendChild(row);
    const note = row.querySelector(".try-example-note");
    row.querySelector("button").addEventListener("click", () => {
      const ex = list[next % list.length];
      next += 1;
      let first = null;
      Object.entries(ex.fields).forEach(([id, value]) => {
        const el = document.getElementById(id);
        if (!el) return;
        setValue(el, value);
        if (!first) first = el;
      });
      note.textContent = `Filled in: ${ex.label}.` + (list.length > 1 ? " Click again for another." : "");
      if (first) first.scrollIntoView({ block: "nearest" });
    });
  }

  function init() { document.querySelectorAll("[data-examples]").forEach(attach); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
  window.SterlingExamples = { EXAMPLES, attach };
})();
