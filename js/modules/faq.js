const FAQ_CATEGORIES = [
  {
    title: "General Information",
    questions: [
      {
        question: "What is MediBot?",
        answer: "MediBot is a care-operations prototype intended to help teams organize patient profiles, a shared medicine catalog, medication plans, schedules, and delivery information."
      },
      {
        question: "Which parts of MediBot are available today?",
        answer: "The web app provides a dashboard, patient and medication management, medication history, delivery records, and this FAQ. Patients, medicines, and medication plans use the shared Flask database; medication events and deliveries are read from that backend, and permitted status changes are saved there. Older browser demo data is preserved but is not automatically imported. Physical robot integration is not implemented."
      },
      {
        question: "Who can use the FAQ?",
        answer: "Any signed-in Administrator, Healthcare Worker, or Viewer can open it. The FAQ is informational; access to other MediBot features still depends on the user's role."
      }
    ]
  },
  {
    title: "Robot Navigation",
    questions: [
      {
        question: "Does MediBot currently control a physical robot?",
        answer: "No. MediBot does not currently communicate with an ESP32 or other robot hardware. Navigation, routing, and live monitoring are planned features, not active robot controls."
      },
      {
        question: "Are the robot's location and battery readings live?",
        answer: "No. Robot details shown on the dashboard are demonstration or simulation values, not readings from a physical device. Do not use them to locate equipment or make care decisions."
      },
      {
        question: "What does a patient station mean?",
        answer: "A station is a label stored on a patient profile in the current prototype. It is not a verified physical waypoint and is not connected to robot navigation."
      }
    ]
  },
  {
    title: "Patient Management",
    questions: [
      {
        question: "How do I add or update a patient profile?",
        answer: "Administrators and Healthcare Workers can open Patients to add, edit, or deactivate profiles. Viewer accounts can browse and search profiles but cannot change them. Changes are saved to the shared backend for this care home."
      },
      {
        question: "How can I find a patient?",
        answer: "Use the patient search to match details such as name, patient ID, room, bed, station, or medication status. The status selector can narrow the list further."
      },
      {
        question: "Is a patient's medication status calculated by MediBot?",
        answer: "No. The profile's medication status is a separate field in the current demo app. It is not a clinical assessment, a dose calculation, or a recommendation."
      }
    ]
  },
  {
    title: "Medication Management",
    questions: [
      {
        question: "Does MediBot calculate or recommend doses?",
        answer: "No. Care staff enter the prescribed quantity and instructions. MediBot does not calculate, validate, or recommend a dose."
      },
      {
        question: "Can a medication plan have more than one dose time?",
        answer: "Yes. A plan can include multiple dose schedule rows. The current interface offers Morning, Afternoon, and Evening periods with a time for each row."
      },
      {
        question: "Where are medicine and medication plan changes saved?",
        answer: "Medicine catalog entries, medication plans, and dose schedules are saved in the shared backend database. Administrators and Healthcare Workers can manage them; Viewers have read-only access."
      }
    ]
  },
  {
    title: "Medicine Delivery",
    questions: [
      {
        question: "Does MediBot dispatch medicine deliveries automatically?",
        answer: "No. MediBot does not currently dispatch or control physical deliveries. Delivery records shown in the app come from the shared backend, but they are care-team records and do not indicate that a robot was dispatched."
      },
      {
        question: "Do delivery statuses confirm that a robot delivered medicine?",
        answer: "No. A Scheduled, In progress, or Completed label in the current demo dashboard is not proof of a physical delivery. No robot telemetry or delivery confirmation is connected."
      },
      {
        question: "Are medication history statuses updated by a robot?",
        answer: "No. Permitted care-team members can record events from an active plan and manually update their statuses in the shared backend. A status such as “Delivered” is not a confirmation from robot hardware."
      }
    ]
  },
  {
    title: "Troubleshooting",
    questions: [
      {
        question: "Why does my FAQ search show no results?",
        answer: "Try a shorter keyword, check the spelling, or clear the search field to show every question again. Search checks question and answer text."
      },
      {
        question: "Why are my patient or medication changes missing on another device?",
        answer: "New patient, medicine, and medication-plan changes are shared through the backend within the same care home. Older LocalStorage demo records were deliberately not imported; they remain in the original browser and are not visible to other users."
      },
      {
        question: "Why was I sent back to the login page?",
        answer: "The application requires a valid signed-in session. Sign in again if your session has expired. If sign-in still fails, contact your MediBot administrator; do not enter real patient information into this prototype."
      }
    ]
  }
];

function questionMarkup({ question, answer }) {
  return `<details class="faq-question" data-faq-question>
    <summary>${question}</summary>
    <div class="faq-answer"><p>${answer}</p></div>
  </details>`;
}

export function renderFaqPage() {
  const questionCount = FAQ_CATEGORIES.reduce((count, category) => count + category.questions.length, 0);

  return `<section class="faq-module" aria-labelledby="faq-title">
    <div class="faq-intro">
      <div>
        <p class="eyebrow">HELP &amp; GUIDANCE</p>
        <h2 id="faq-title">Frequently asked questions</h2>
        <p>Find answers about MediBot's current tools and planned capabilities.</p>
      </div>
      <label class="faq-search" for="faq-search">
        <span>Search FAQs</span>
        <input id="faq-search" type="search" placeholder="Search by keyword..." autocomplete="off">
      </label>
    </div>
    <p class="faq-result-count" id="faq-result-count" role="status" aria-live="polite">Showing ${questionCount} questions across ${FAQ_CATEGORIES.length} categories</p>
    <div class="faq-categories">
      ${FAQ_CATEGORIES.map((category) => {
        const categoryId = category.title.toLocaleLowerCase().replace(/\s+/g, "-");
        return `<section class="faq-category" data-faq-category aria-labelledby="faq-category-${categoryId}">
          <div class="faq-category-heading">
            <h3 id="faq-category-${categoryId}">${category.title}</h3>
            <span>${category.questions.length} questions</span>
          </div>
          <div class="faq-question-list">${category.questions.map(questionMarkup).join("")}</div>
        </section>`;
      }).join("")}
    </div>
    <p class="faq-no-results" data-faq-empty hidden>No FAQs match that search. Try another keyword.</p>
  </section>`;
}

export function filterFaqPage(root, query) {
  const terms = query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  let visibleQuestions = 0;
  let visibleCategories = 0;

  root.querySelectorAll("[data-faq-category]").forEach((category) => {
    let categoryQuestions = 0;
    const categoryTitle = category.querySelector("h3").textContent.toLocaleLowerCase();
    category.querySelectorAll("[data-faq-question]").forEach((item) => {
      const searchableText = `${categoryTitle} ${item.textContent}`.toLocaleLowerCase();
      const matches = terms.every((term) => searchableText.includes(term));
      item.hidden = !matches;
      if (matches) categoryQuestions += 1;
    });
    category.hidden = categoryQuestions === 0;
    visibleQuestions += categoryQuestions;
    if (categoryQuestions) visibleCategories += 1;
  });

  const resultCount = root.querySelector("#faq-result-count");
  const emptyState = root.querySelector("[data-faq-empty]");
  const questionLabel = visibleQuestions === 1 ? "question" : "questions";
  const categoryLabel = visibleCategories === 1 ? "category" : "categories";
  resultCount.textContent = terms.length
    ? `Found ${visibleQuestions} ${questionLabel} in ${visibleCategories} ${categoryLabel}`
    : `Showing ${visibleQuestions} ${questionLabel} across ${visibleCategories} ${categoryLabel}`;
  emptyState.hidden = visibleQuestions > 0;
}
