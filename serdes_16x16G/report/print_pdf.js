// Print report/serdes_16x16G_report.html to PDF with headless Chromium (Playwright).
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const html = path.resolve(__dirname, 'serdes_16x16G_report.html');
  const pdf = path.resolve(__dirname, 'serdes_16x16G_report.pdf');
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + html, { waitUntil: 'networkidle' });
  await page.pdf({
    path: pdf, format: 'A4', printBackground: true, preferCSSPageSize: true,
    displayHeaderFooter: true,
    headerTemplate: '<div style="font-size:7px;width:100%;padding:0 15mm;color:#888;text-align:right">16 × 16 Gb/s SerDes: design report</div>',
    footerTemplate: '<div style="font-size:7px;width:100%;text-align:center;color:#888"><span class="pageNumber"></span> / <span class="totalPages"></span></div>',
  });
  await browser.close();
  console.log('wrote', pdf);
})();
