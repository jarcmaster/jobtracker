/**
 * main.js — tiny UX helpers for the Job Tracker
 *
 * Why a separate file: keeps behavior out of inline HTML and is easy to extend later.
 */

document.addEventListener("DOMContentLoaded", function () {
  // Confirm before destructive POST (delete application)
  document.querySelectorAll("form[data-confirm-delete]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (!window.confirm("Delete this application and all related follow-ups, resumes, and interviews?")) {
        e.preventDefault();
      }
    });
  });
});
