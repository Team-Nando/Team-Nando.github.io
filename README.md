# Prof Nando Ochoa's website

A static website for GitHub Pages. It is organised by training topic, in teal and white, with the menu at the left. It needs Python 3.12 or later and no other packages.

## Change something

* Papers, reports and talks: edit the Google Sheets, which are linked at the top of each list. The site copies them every day. To update it straight away, open Actions, then "Publish website", and choose "Run workflow". Don't edit those four `content/*.csv` files, as the next update replaces them.
* Training topics: each has a page in `pages/`, such as `pages/operating-envelopes.html`, with its introduction. The rest comes from two files:
  * `content/topics.json`: the boxes on Home and, for each topic, its courses, webinars, tutorial slides, projects with their key reports, magazine articles and theses. Each webinar and report is found by its link or, if that changed, by its title, so the numbers in the sheets can change. `at` is the address of a project on the Projects page.
  * `content/training.json`: the notebooks and files of each topic, in learning order. `use` repeats material of another topic.
  * In the page, `{{learn:TOPIC}}`, `{{practise:TOPIC}}` and `{{deeper:TOPIC}}` show them.
* Courses: edit `content/courses.json`. The All Courses and Webinars page is built from it and from every talk that has a video link. `content/more-recordings.csv` holds recordings that are missing from the talks sheet.
* Page text: edit `pages/*.html`. `{{heading:TITLE|PHOTO}}` is the top of a page (the photo is optional), and `{{list:NAME}}` shows a list from `content/` with search and filters.
* Profile links at the bottom of all pages and on Contact: `PROFILES` in `build.py`.
* Reports on the Projects page: `{{reports:NAME}}` lists the reports whose project in the reports sheet is NAME, and `{{reports:=TITLE}}` shows a single report. Reports not used by any project are only in Technical Reports.
* Projects page: each project in `pages/projects.html` has its topics in `data-t` (hc hosting capacity, oe operating envelopes, dd data-driven and AI, pv solar PV, ba batteries, ev electric vehicles, nm network modelling) and, in `class="has"`, the label that says what is inside. Update the label when you add a website, webinar or report.
* Menu and footer links: edit `MENU` and `SHORT` at the top of `build.py`. `MOVED` sends old addresses to the pages that replaced them.
* Colours: the first lines of `static/style.css`. Position of the menu: `static/layout.css`, which can be replaced without touching the pages. Photos: `static/img/`.

Run `python build.py` and open `dist/index.html` to check the result.

## If a list doesn't update

A sheet that can't be read, or that looks wrong, is left out and the site keeps its last good list. The run is then marked as failed in Actions, with a message that says what to fix. This happens when a column is renamed, added at the right or moved, a date is not a date, an item number is used twice, or more than a tenth of the rows are gone. A row without a title is ignored until it has one.

## Publish

The site is published at https://team-nando.github.io/ on every push to `main` and once a day. In the repository settings, Pages has its Source set to "GitHub Actions".

Commit `5a726d0` holds the website as it was before it was organised by topic.
