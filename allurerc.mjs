// Allure Report 3 configuration (used by `npx allure generate`).
// singleFile: the whole report is one HTML file you can open by double-clicking.
export default {
  name: "Airspace Zone Manager - Test Report",
  output: "reports/allure-report",
  plugins: {
    awesome: {
      options: {
        singleFile: true,
        reportLanguage: "en",
        groupBy: ["parentSuite", "epic", "feature"],
      },
    },
  },
};
