import js from "@eslint/js";
import eslintConfigPrettier from "eslint-config-prettier";
import globals from "globals";

/**
 * Shared runtime globals across templates, CDN libraries, and UMD/window helpers (#2310).
 * Keeps `no-undef` strict while avoiding false positives on cross-script APIs.
 */
const appRuntimeGlobals = {
  ...globals.browser,
  // Third-party libraries loaded via SRI-pinned CDN tags in templates
  Chart: "readonly",
  bootstrap: "readonly",
  monaco: "readonly",
  marked: "readonly",
  DOMPurify: "readonly",
  hljs: "readonly",
  SpeechRecognition: "readonly",
  webkitSpeechRecognition: "readonly",
  webkitAudioContext: "readonly",
  // Shared application helpers exposed on window by modules/utils.js and companions
  escapeHtml: "readonly",
  showToast: "readonly",
  getCsrfToken: "readonly",
  copyToClipboard: "readonly",
  copyWithFeedback: "readonly",
  announceCopyStatus: "readonly",
  extractPlainText: "readonly",
  writeToClipboard: "readonly",
  apiFetch: "readonly",
  countParas: "readonly",
  countWords: "readonly",
  initChartAccessibility: "readonly",
  toggleChartTableView: "readonly",
  ChartPalette: "readonly",
  SessionDraftManager: "readonly",
  trackerOffline: "readonly",
  GradeConverter: "readonly",
  OASandboxRunner: "readonly",
  VocabularyAutocomplete: "readonly",
  PerfDomUtils: "readonly",
  isReducedMotion: "readonly",
  getMotionPreference: "readonly",
  setMotionPreference: "readonly",
  clearAllInterviewDrafts: "readonly",
  // Conditional UMD / CommonJS test environment guards (`typeof module !== "undefined"`)
  module: "readonly",
  exports: "readonly",
  process: "readonly",
  global: "readonly",
};

const sharedRules = {
  ...js.configs.recommended.rules,
  "no-unused-vars": [
    "error",
    {
      args: "after-used",
      argsIgnorePattern: "^_",
      varsIgnorePattern: "^_",
      caughtErrors: "none",
    },
  ],
  "no-empty": ["error", { allowEmptyCatch: true }],
  "no-debugger": "error",
  eqeqeq: ["error", "smart"],
  "no-eval": "error",
  "no-implied-eval": "error",
};

const classicModuleUmdFiles = [
  "static/js/modules/analysis_aria_announcer.js",
  "static/js/modules/dialog_focus_return.js",
  "static/js/modules/dynamic_dialog_a11y.js",
  "static/js/modules/focus_restoration.js",
  "static/js/modules/form_validation_preserver.js",
  "static/js/modules/interview_draft_recovery.js",
  "static/js/modules/reduced_motion.js",
];

const topLevelEsmFiles = [
  "static/js/applications.js",
  "static/js/ctc_calculator.js",
  "static/js/grade_converter.js",
  "static/js/phone_screening.js",
  "static/js/script.js",
];

export default [
  {
    // Vendored third-party @vercel/analytics pre-compiled bundle
    ignores: ["static/js/vercel-analytics.js"],
  },
  {
    files: ["static/js/modules/**/*.js", ...topLevelEsmFiles],
    ignores: classicModuleUmdFiles,
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "module",
      globals: appRuntimeGlobals,
    },
    rules: sharedRules,
  },
  {
    files: ["static/js/*.js", ...classicModuleUmdFiles],
    ignores: topLevelEsmFiles,
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "script",
      globals: appRuntimeGlobals,
    },
    rules: sharedRules,
  },
  eslintConfigPrettier,
];
