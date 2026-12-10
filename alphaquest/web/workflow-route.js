"use strict";
// Resolve the hash before first paint, including direct links to a saved OOS job.
window.campaignWorkflowRoute = () => location.hash.match(/^#campaigns\/workflows\/([a-f0-9]{32})\/(mechanic_validation|is_broad|is_narrow|oos)(?:\?(?:job=([a-f0-9]{32})|broad_trial=(\d+)))?$/);
function updateWorkflowLayout() {
  document.documentElement.classList.toggle('oos-route', window.campaignWorkflowRoute()?.[2] === 'oos');
}
updateWorkflowLayout();
window.addEventListener('hashchange', updateWorkflowLayout);
