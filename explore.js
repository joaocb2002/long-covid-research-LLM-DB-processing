const matrix = JSON.parse(document.querySelector("#pair-counts").textContent);
const anchor = document.querySelector("#anchor");
const partner = document.querySelector("#partner");
const number = new Intl.NumberFormat("en-US");
const percent = new Intl.NumberFormat("en-US", {style: "percent", minimumFractionDigits: 1});
anchor.value = "pounding_heartbeat";
partner.value = "normal_rate_during_symptoms";

function paintPair() {
  const a = anchor.value;
  const b = partner.value;
  const both = matrix[a][b];
  const total = matrix[a][a];
  const aName = anchor.selectedOptions[0].textContent.toLowerCase();
  const bName = partner.selectedOptions[0].textContent.toLowerCase();
  document.querySelector("#pair-result").textContent =
    `${number.format(both)} of ${number.format(total)} accounts reporting ${aName} (${percent.format(both / total)}) also described ${bName} somewhere in their selected posts or comments.`;
  for (const option of partner.options) option.disabled = option.value === a;
  for (const option of anchor.options) option.disabled = option.value === b;
}
anchor.addEventListener("change", paintPair);
partner.addEventListener("change", paintPair);
document.querySelector("#swap").addEventListener("click", () => {
  const previous = anchor.value;
  anchor.value = partner.value;
  partner.value = previous;
  paintPair();
});
paintPair();
document.querySelector("#pair-tool").hidden = false;

const search = document.querySelector("#search");
const featureRows = Array.from(document.querySelectorAll("#frequencies tbody tr"));
function filterFeatures() {
  const term = search.value.toLowerCase().trim();
  let visible = 0;
  for (const row of featureRows) {
    const name = row.querySelector("th").textContent;
    row.hidden = !(name + " " + row.dataset.code).toLowerCase().includes(term);
    if (!row.hidden) visible++;
  }
  document.querySelector("#matches").textContent = visible ? `${visible} of ${featureRows.length} features` : "No matching features";
}
search.addEventListener("input", filterFeatures);
filterFeatures();
document.querySelector("#searchbox").hidden = false;
