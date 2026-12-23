---
type: reference
description: Every field each source returns and every query parameter its API accepts, measured over the full postings saved since 2026-09-26, with whether the pipeline reads each and where a posting states experience. The inventory that makes "use everything that is fetched" checkable, and the procedure for each new source.
status: current
---

# Platform fields

**The rule this enforces: use everything that is fetched.** A request already
paid for that returns a structured field the pipeline throws away is the
cheapest improvement available, and the most easily forgotten, because
nothing anywhere says the field exists.

**Re-measured 2026-10-02**, on what the pipeline fetches now. The first
measurement, 2026-09-17, read Himalayas' browse feed and Greenhouse without
descriptions; both changed on 2026-09-26. Its tables are kept at the end as
history.

## How this was measured

**The corpus is every posting the pipeline has saved whole**, the operator's
D11 (ADR-0051): the private repository's full branch, one file per run since
2026-09-26, each posting exactly as its board returned it. The first copy of
each posting was counted:

| Source | Postings | Boards | Request |
|---|---|---|---|
| Greenhouse | 823 | 9 | `boards-api.greenhouse.io/v1/boards/<board>/jobs?content=true` |
| Lever | 63 | 2 | `api.lever.co/v0/postings/<board>?mode=json` |
| Himalayas | 809 | 1 | `himalayas.app/jobs/api/search?country=Pakistan&sort=recent&page=<n>` |

For each field: its JSON type, and the share of postings where it is present
and not empty. One level of nesting is shown, as `object.field`. **"Read"
means the adapter's source names the field**, matched as a quoted string, so
a field the docstring mentions and the code ignores counts as unread. Rates
are of this corpus: Lever's 63 postings from two boards say more about two
employers than about Lever.

Nothing here identifies a posting: field names, types, rates, and the
category names a provider defines. The measurement script is in
`logs/2026-10-02-the-closure-test-and-every-field.md`.

## Where a posting states experience

**No source gives years of experience as a field.** A number of years
appears only inside the description text, which the pipeline reads for it
since 2026-10-02 (below, "Decided"). **Three sources state a level:
Himalayas and SmartRecruiters, on every posting**, which the level rule reads
since 2026-10-02 and 2026-10-17, **and Workable, on some**, read since
2026-10-17.

| Source | A stated level | Years as a field | Description states a number of years |
|---|---|---|---|
| Greenhouse | None standard. One board's custom `metadata` carries "Workday P Level", a grade code, on 269 postings | No | 435 of 823, 53% |
| Lever | `categories.level` exists in Lever's schema and filters, and neither board sets it: 0 of 63 | No | 42 of 63, 67% |
| Himalayas | `seniority`, 100%: Entry-level, Mid-level, Senior, Manager, Director, Executive, one or more | No | 406 of 809, 50% |
| SmartRecruiters | `experienceLevel.label`, 100% of 20 on 2026-10-17: Entry Level 9, Internship 6, Mid-Senior Level 4, Executive 1 | No | not counted |
| Workable | `experience`, one value where present: 20 of the 47 postings saved by 2026-10-16, Entry level 8, Mid-Senior level 6, Associate 4, Director 2 | No | not counted |
| Ashby | None: no level field on any of 33 postings, 2026-10-17 | No | not counted |

"States a number of years" counts descriptions with a phrase like "3 years",
"3+ years" or "3-5 yrs". It also matches "10 years in business", so it is an
upper bound on postings that ask for experience in years, not a count of
them. The rule's own reading is stricter (`src/description.py`): over the
1,708 postings saved by the evening of 2026-10-02 it finds years asked in
447 of 834 Greenhouse postings, 50 of 65 Lever and 386 of 809 Himalayas.

**What Himalayas' level would change, measured** over the 809 postings, each
put through the real adapter and filter chain at the moment it was saved:
- the chain keeps 67;
- **Himalayas labels 35 of those 67 Senior or above**: 32 Senior alone, 3
  with Senior among other levels;
- the title rule's seniority words dropped 45 postings Himalayas labels
  Senior or above (42 Senior alone), the ones whose title says so.

So about half of the Himalayas rows reaching the display were, by the
source's own label, senior roles. Reading the label was a rule change, and
the operator's (ADR-0032 is the title-word rule): he made it on 2026-10-02.

## Greenhouse

| Field | Type | Populated | Read | Note |
|---|---|---|---|---|
| `id` | number | 100% | yes | identity |
| `title` | string | 100% | yes | |
| `absolute_url` | string | 100% | yes | canonical URL, given |
| `company_name` | string | 100% | yes | |
| `first_published` | string | 100% | yes | ISO-8601. Measure A's field |
| `location`, `location.name` | object, string | 100% | yes | one free-text string |
| `content` | string | 100% | **yes**, since 2026-10-02 | the description, HTML-escaped, since `?content=true`. Read for the years asked, a required place and on-site work; the row keeps only those. Saved whole privately (D11) |
| `departments` | list | 100% | no | since `?content=true` |
| `offices` | list | 99.6% | **yes**, since 2026-10-02 | each office's `location`, "City, Region, Country": the posting's structured place, read by the location rule only where the free text names nothing it knows |
| `updated_at` | string | 100% | no | deliberately: bulk-stamped, ADR-0018 |
| `data_compliance` | list | 100% | no | GDPR flags |
| `language` | string | 100% | no | |
| `internal_job_id`, `requisition_id` | number, string | 99.6% | no | |
| `metadata` | list | 61.0% | **in part**, since 2026-10-02 | a `Country` field as a structured place, and a `Work Type` or `Job Type` field as the stated workplace; the rest unread. Each board's custom fields. One board accounts for most: "Workday P Level", "Job Family", "Worker Type", "Time Type", "Pay Rate Type" and nine more on 269 postings; "Employment Type" on 196 |
| `education` | string | 30.4% | no | a requirement flag, not a value |
| `include_ai_disclaimer`, `ai_opt_out_request_url`, `ai_disclaimer` | bool, string | 2.6 to 10.3% | no | |
| `employment` | string | 0.9% | no | |
| `application_deadline` | null | 0% | yes | read, never populated |

### What the unread Greenhouse fields hold

Measured 2026-10-02 over the same 823 postings `[VERIFIED]`.

- **`application_deadline` is already used.** The adapter reads it as the
  posting's expiry. A deadline already passed drops the posting at fetch
  (the expiry rule), and one that passes while it is shown marks it
  `Closed`. It is empty on all 823, on every board configured.
- **`internal_job_id` is the employer's job behind the posting; one job can
  have several postings**, one per city: 499 distinct over 823, and 380
  postings share theirs. **`requisition_id` is the employer's own requisition
  code**: 484 distinct, 407 shared. Either would group city copies exactly,
  where the pipeline groups by employer, normalised title and publication
  date (ADR-0001). Both bear on the repost question of 2026-09-30.
- **`updated_at` is not a freshness signal.** Boards bulk-stamp it: 16 of 21
  Careem postings share one instant, and on 2026-09-30, 303 postings first
  published over 180 days earlier had been updated in the previous 30.
  ADR-0018 bars it as a publication date.
- **`metadata` is each employer's own custom fields**, on 5 of 9 boards. What
  carries meaning for the operator:
  - **`Work Type`**, one board, 269 postings: Hybrid 140, Remote 80, Office
    Based 47. A structured workplace flag;
  - **`Job Type`**, one board: Remote, 16;
  - **`Country`**, one board, 21 postings: United Arab Emirates 12, Pakistan 7;
  - **`Workday P Level`**, one board: P1 12, P2 31, P3 33, P4 84, P5 31. That
    employer's internal grade; what each grade means is not published;
  - **`Employment Type`**, `Time Type`, `Worker Type`: Regular, Full-time,
    Fixed-Term, Contractor.

  Five fields name people: `Hiring Manager`, `Job Approver`, `Job HRBP`,
  `SOURCER (TA)`. They are public in the employer's API and are saved only
  in the private full branch. **No file in this repository records them.**
- **`content`, the description,** states a number of years on 53%. On the
  location question: of the location-dropped postings whose description
  mentions Pakistan, "anywhere" or "worldwide remote", 3 pass every other
  rule, and all 3 are correct drops. One is open to anywhere in Latin
  America only; two are Vietnam roles whose company has a Pakistan office. **No
  missed posting found.** Of 13 postings passing every rule but age, no
  description restricts the role to a country.
- **`offices` names a structured place,** "City, Region, Country", on 352 of
  831 office entries. It is not authoritative: a "Remote - India, Pakistan"
  posting lists offices in India and Mexico only.

## Lever

| Field | Type | Populated | Read | Note |
|---|---|---|---|---|
| `id` | string | 100% | yes | identity |
| `text` | string | 100% | yes | the title |
| `hostedUrl` | string | 100% | yes | canonical URL |
| `createdAt` | number | 100% | yes | epoch ms. Meaning unconfirmed, so never dropped for age (D14) |
| `categories.location` | string | 100% | yes | |
| `categories.allLocations` | list | 100% | no | every location, where `location` is one |
| `categories.team` | string | 100% | no | |
| `categories.commitment` | string | 96.8% | no | full time, part time and the like |
| `categories.department` | string | 63.5% | no | |
| `workplaceType` | string | 100% | **yes**, since 2026-10-02 | remote 41, on-site 22. The stated workplace: on site or hybrid feeds D13's on-site rule; remote adds nothing |
| `country` | string | 100% | **yes**, since 2026-10-02 | ISO-2. The posting's structured place, read where the free text names nothing the rule knows |
| `applyUrl` | string | 100% | no | |
| `description`, `descriptionBody` | string | 100% | **`description`**, since 2026-10-02 | HTML. Read with `lists` and `additional` for the description rules; the row keeps only what they derive. `descriptionBody`, the same without the opening, is not read |
| `descriptionPlain`, `descriptionBodyPlain` | string | 95.2%, 81.0% | no | the same as plain text |
| `lists` | list | 100% | **yes**, since 2026-10-02 | named sections: responsibilities, requirements. Where Lever's years are stated |
| `additional`, `additionalPlain` | string | 65.1% | **`additional`**, since 2026-10-02 | the closing text |
| `opening`, `openingPlain` | string | 61.9% | no | |
| `salaryRange` (`min`, `max`, `currency`, `interval`) | object | 12.7% | no | |
| `salaryDescription`, `salaryDescriptionPlain` | string | 1.6% | no | |

**No employer field**, which is why ADR-0026 derives it from the board.

### What the unread Lever fields hold

Measured 2026-10-02 over the 63 postings `[VERIFIED]`.

- **`lists` is the description's structured half:** headed sections, each
  `{text, content}`. The headings seen include "Responsibilities",
  "Requirements", "Nice to Have", "Benefits", and one board's heading on the
  experience that helps. **The years of experience live here: 50 of 63
  postings state a number of years inside `lists`, and 4 inside
  `description`.** A rule on experience over Lever must read `lists`.
- **`opening` is the introduction**, median 31 words. `description` is the
  opening plus the role's summary, median 128 words. `descriptionBody` is
  the summary without the opening. Each has a `Plain` twin without HTML.
- **`additional` is the closing text**, median 135 words: the company,
  benefits, the equal-opportunity statement.
- **`categories.location` is often a city:** "Dallas, TX", "Manila",
  "Kochi", "Bucharest". The location rule recognises countries, regions
  and Pakistani cities. A foreign city is unclear to it, so the posting is
  kept.
- **`country` and `workplaceType` say where the role is**, on 100%. On the 63:
  - remote in Pakistan 9, kept;
  - remote in India 15: 12 dropped on their "India" location, 3 kept as
    unclear cities;
  - remote in Romania 2, dropped;
  - **kept, though Lever places them in another country:** 19 on site in
    the United States, 3 on site in Germany, Britain and Romania, 7 remote
    in the United States, 6 in the Philippines, 3 in India, 1 each in
    Colombia and Britain.
- **`categories.allLocations` lists every place a posting is open in,**
  longer than one on 40 postings. None of the dropped postings lists
  Pakistan there: no posting was missed.

## Himalayas, the Pakistan search

| Field | Type | Populated | Read | Note |
|---|---|---|---|---|
| `guid` | string | 100% | yes | identity, a URL |
| `title` | string | 100% | yes | |
| `companyName` | string | 100% | yes | |
| `applicationLink` | string | 100% | yes | |
| `pubDate` | number | 100% | yes | epoch seconds |
| `expiryDate` | number | 100% | yes | epoch seconds. Closes a posting on its date (ADR-0050), and since 2026-10-02 the only way a Himalayas posting closes |
| `locationRestrictions` | list of country names | 10.8% | yes | empty on 722 of 809: open to every country, which the search returns with those listing Pakistan |
| `seniority` | list | 100% | **yes**, since 2026-10-02 | **the stated level**, read by the level rule. Counts by label below |
| `timezoneRestrictions` | list of numbers | 100% | no | UTC offsets the employer hires in. Never empty in this corpus. The operator: "time zone is not an issue" |
| `employmentType` | string | 100% | no | Full Time 581, Contractor 178, Part Time 22, Intern 9, Temporary 8, Volunteer 8, Other 3 |
| `categories` | list | 100% | no | role tags |
| `parentCategories` | list | 79.5% | no | |
| `excerpt` | string | 100% | no | the description's first sentences |
| `description` | string | 100% | **yes**, since 2026-10-02 | HTML. Read for the description rules; the row keeps only what they derive. Saved whole privately |
| `companySlug` | string | 100% | no | |
| `companyLogo` | string | 80.3% | no | |
| `salaryPeriod` | string | 100% | no | |
| `currency` | string | 30.3% | no | |
| `minSalary`, `maxSalary` | number | 15.9% | no | |

**`seniority` by label**, counting a posting under each level it lists:
Mid-level 344, Senior 285, Entry-level 84, Manager 84, Director 44,
Executive 28. 751 of 809 list one level.

### The Himalayas job page, field by field

What the operator reads on a posting's page, and where it is in what the
pipeline receives:

| On the page | In the API | Read |
|---|---|---|
| Apply before | `expiryDate` | yes: a passed date closes the posting |
| Posted on | `pubDate` | yes: the publication date, judged at first sight (D14) |
| Job type | `employmentType` | no |
| Experience level | `seniority` | yes: the level rule |
| Location requirements | `locationRestrictions`. Empty shows as "open to candidates from all countries" | yes: the location rule (D13) |
| Hiring timezones | `timezoneRestrictions` | no, by the operator's ruling |
| Job categories | `categories`, `parentCategories` | no |
| Skills | **not in the API response.** None of the 20 fields carries them, so the site shows something the API does not give |  |
| Browse similar jobs | the site's navigation, not data |  |
| The description | `description`, `excerpt` | `description` read for the description rules; `excerpt` not |

## Manatal, the career site's endpoint

`www.careers-page.com/api/v1.0/c/{slug}/jobs/?page={n}`, which Manatal does not document, accepted by the operator on 2026-10-07 for all nine registry boards: its documented endpoint served five of the nine and gave no working link to a posting. Measured 2026-10-07 over 393 postings on five boards, saved on 2026-10-04 and 10-07 `[VERIFIED]`:

| Field | Type | Populated | Read | Note |
|---|---|---|---|---|
| `id` | number | 100% | yes | identity |
| `hash` | string | 100% | yes | the posting's own page, `careers-page.com/{slug}/job/{hash}`; the documented endpoint's `id` opens a 404 |
| `position_name` | string | 100% | yes | the title |
| `description` | string | 100% | yes | HTML, for the description rules; the row keeps only what they derive |
| `location_display` | string | 98.2% | yes | the place as shown, read before `city`, `state` and `country` |
| `city`, `country` | string | 98.2% | yes | `country` is the posting's structured place |
| `state` | string | 50.4% | yes | |
| `organization_name` | string | 87.3% | yes | the employer; absent on some boards, which take the board's configured name |
| `address` | string | 39.9% | no | an office's street address |
| `salary_min`, `salary_max`, `currency_code` | string | 12.0% | no | |
| `is_pinned_in_career_page`, `is_salary_visible` | boolean | 100% | no | |
| `zipcode` | string | 0% | no | |

**No date of any kind, and no workplace field**, on any of the 640 distinct postings read across the nine boards and both endpoints on 2026-10-04. The documented endpoint's `created_at__gte` filter works and brackets the day a posting was created; nothing reads it, since whether creation means publication is unmeasured.

**Twenty postings a page when `page_size` asks it**, under `results` beside `count` and `next`. *(Stale since 2026-10-08, corrected 2026-10-15: this said twenty whatever `page_size` asks, true when measured on 2026-10-04 and 10-07. Read on 2026-10-15, a page holds ten unless asked and twenty at most, and the first run with all nine boards, 2026-10-08T19:11Z, already spent 77 requests, ten a page to the request, so the default fell between those dates. The adapter asks twenty since 2026-10-15, so ITC's walk is about 24 requests, not 48.)* **The pages are not stable on every board:** ITC Worldwide's 24 pages on 2026-10-04 gave 477 reads of 338 distinct postings, where Abacus Consulting's nine on 2026-10-07 gave its 168 once each. The adapter keeps a repeated posting once, and a later walk reads one this walk missed.

**The two endpoints list different numbers:** Abacus Consulting showed 217 on the documented endpoint on 2026-10-04 and 168 on this one on 2026-10-07.

## Workable

`www.workable.com/api/accounts/{subdomain}?details=true`, Workable's documented public endpoint, which answers with a redirect to `apply.workable.com/api/v1/widget/accounts/{subdomain}`, undocumented; the client follows it within one request. Measured 2026-10-08 over 78 postings on six boards, saved on 2026-10-04 `[VERIFIED]`:

| Field | Type | Populated | Read | Note |
|---|---|---|---|---|
| `shortcode` | string | 100% | yes | identity |
| `title` | string | 100% | yes | |
| `url` | string | 100% | yes | the job's own page. The spec describes `url` as the form and `application_url` as the page; the responses show the reverse |
| `application_url`, `shortlink` | string | 100% | no | the form, and a short link to the page |
| `published_on` | string | 100% | yes | a date without a time, "The publication date of the job" by the spec; read as that day's start in UTC |
| `created_at` | string | 100% | no | a date, "The timestamp the job created" by the spec |
| `city`, `state` | string | 76.9%, 75.6% | yes | |
| `country` | string | 100% | yes | |
| `locations` (`countryCode`, `country`, `city`, `region`, `hidden`) | list | 100% | **`countryCode`** | ISO-2, the posting's structured places |
| `telecommuting` | boolean | 100% | yes | true on 22 of 78; a remote role |
| `workplace_type` | string | 0% | yes, where present | documented by the spec, returned on none |
| `description` | string | 100% | yes | HTML, for the description rules |
| `experience` | string | 50.0% | **yes**, since 2026-10-17 | **the stated level**, "Entry level", "Mid-Senior level", "Associate", "Director", read by the level rule |
| `industry`, `employment_type`, `education`, `department`, `function`, `code` | string | 74.4%, 70.5%, 62.8%, 34.6%, 21.8%, 0% | no | |

The account's `name` sits beside `jobs` and is the employer; its `description`, the account's own prose, is not read.

## SmartRecruiters

`api.smartrecruiters.com/v1/companies/{company}/postings`, SmartRecruiters' documented public Posting API, no authentication for public postings, 100 a page under `content` beside `totalFound`, `offset` and `limit`. **The description is on a second endpoint**, `.../postings/{id}`, one request a posting, so the run asks for it once per posting, ever, at first sight (ADR-0028); a later run reads the posting from the list alone. Measured 2026-10-17 over the 20 postings on the registry's two boards, OneScreen and SeekaTechnology, ten each, and one detail on each `[VERIFIED]`:

| Field | Type | Present | Read | Notes |
|---|---|---|---|---|
| `id` | string | 100% | yes | the identity |
| `name` | string | 100% | yes | the title |
| `releasedDate` | string | 100% | yes | ISO time in UTC. SmartRecruiters does not define it. It did not move on any of 9 postings read on 2026-09-16 and again on 2026-10-17, and the one posting new between carried a date between. **The operator's decision of 2026-10-17: trusted as the publication date.** 10 of 20 were released in 2026, one since 2026-09-17; OneScreen still lists postings released in 2023 |
| `company.name`, `company.identifier` | string | 100% | yes | the employer, and the handle the job page's link is built from |
| `location.fullLocation` | string | 100% | yes | the place, its empty and repeated parts removed: "Islamabad,, Islamabad, Pakistan" reads "Islamabad, Pakistan" |
| `location.country` | string | 100% | yes | ISO-2 in lower case: pk 14, my 5, id 1 |
| `location.remote`, `location.hybrid` | boolean | 100% | yes | remote on 10, hybrid on 1; neither set says nothing, as Workable's `telecommuting` false does |
| `location.city`, `location.region` | string | 100%, 85% | city only, where `fullLocation` is empty | |
| `experienceLevel` | object | 100% | **`label`** | **the stated level**: Entry Level 9, Internship 6, Mid-Senior Level 4, Executive 1. The level rule drops only the levels configured above mid |
| `typeOfEmployment`, `function`, `industry`, `department` | object | 100%, 100%, 100%, 0% with a label | no | the job type is not filtered on any source, the operator's decision of 2026-10-02 |
| `customField` | list | 100% | no | the country again, and a brand |
| `ref`, `refNumber`, `uuid`, `jobAdId`, `language`, `visibility`, `defaultJobAd` | | 100% | no | `ref` is the detail's API address |

**The detail**, one posting, carries the list's fields and these:

| Field | Type | Read | Notes |
|---|---|---|---|
| `jobAd.sections` | object | **yes** | four sections, `companyDescription`, `jobDescription`, `qualifications` and `additionalInformation`, each `{title, text}`, the text HTML: the description rules read all four |
| `postingUrl` | string | **yes** | the job's own page, preferred to the page built from the list, which answered 200 and named the posting on 2026-10-17 |
| `applyUrl`, `referralUrl` | string | no | the form, and a referral link |
| `creator` | object | no | a person, stripped from every cassette |
| `location.hybridDescription`, `compensation` | | no | employer prose, stripped from every cassette, and pay, on one of the two |

**What today's rules make of the 20**, read from the list on 2026-10-17: none is kept. The title rule drops 16, location 2, the level rule 1 (Executive) and age 1. Brief 10 measured 0 of 20 on 2026-10-04.

## Ashby

`api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true`, Ashby's documented public job board API, no authentication, one request a board: every listed posting with its description, under `jobs` beside `apiVersion`. No detail request. Measured 2026-10-17 over the 33 postings on the registry's two boards, Overjet 30 and deeter-analytics 3 `[VERIFIED]`:

| Field | Type | Present | Read | Notes |
|---|---|---|---|---|
| `id` | string | 100% | yes | the identity, a UUID; the last segment of `jobUrl` on 33 of 33 |
| `title` | string | 100% | yes | |
| `jobUrl` | string | 100% | yes | the posting's own page on `jobs.ashbyhq.com` |
| `publishedAt` | string | 100% | yes | ISO time with an offset, converted to UTC. **Ashby defines it as when the posting was last published**, so a republish of the same posting moves it (ADR-0052's row of 2026-10-09). The run keeps the first value: it stores only identities it has not seen, and the seen store keeps the first date it recorded. 32 of 33 published in 2026, 12 since 2026-09-17, 5 since 2026-10-10 |
| `location` | string | 100% | yes | the posting's own place: "Lahore, Pakistan", "Salt Lake City, UT", "United States, Remote" |
| `secondaryLocations[].location` | string | 13 of 33 non-empty | yes | further places, read as places of their own: Overjet's Egypt posting lists Pakistan second. The location text joins every place with semicolons, so D13 drops a posting only when every place is closed |
| `address.postalAddress.addressCountry`, and each secondary location's | string | 25 of 33 primary; `address` null on 8, each "United States, Remote" | yes | a country's **name**, not a code, as the structured places: United States 39, Pakistan 5, Egypt 3, Philippines 2 across every place |
| `workplaceType` | string | 100% | yes | Remote 16, Hybrid 15, OnSite 2 |
| `isRemote` | boolean | 100% | no | true on every Hybrid posting as well as every Remote one, so it cannot tell them apart |
| `descriptionHtml` | string | 100% | **yes** | the description rules read it; stripped from every cassette |
| `descriptionPlain` | string | 100% | no | the same text without markup; stripped from every cassette |
| `employmentType` | string | 100% | no | FullTime on 33; the job type is not filtered on any source |
| `department`, `team` | string | 100% | no | |
| `compensation`, `shouldDisplayCompensationOnJobPostings` | | 100% | no | a pay band on 1 posting, figures only |
| `isListed` | boolean | 100%, true on 33 | no | an unlisted posting has not been seen, so none is filtered |
| `applyUrl` | string | 100% | no | `jobUrl` plus `/application` on 33 of 33 |

**No company field and no stated level.** Every key on all 33 was enumerated: the employer is the board's alias, provenance `slug`, as on Lever (ADR-0026).

**What today's rules make of the 33**, through the real chain on 2026-10-17: none is kept. The title rule drops 32 and the seniority rule 1 ("Staff Software Engineer", in Lahore). Five list Pakistan among their places. Brief 10 measured 0 of 25 on 2026-10-04.

## Hacker News

ADR-0063's second wave, first, built 2026-10-18. Two feeds through Algolia's Hacker News API, keyless, no limit stated (research 0005), each an aggregator whose rows keep to the private store:

- **The monthly "Ask HN: Who is hiring?" thread**, `hackernews`, two requests a run. `search_by_date?tags=story,author_whoishiring` finds the account's newest stories, of which the newest titled "Ask HN: Who is hiring?" is followed, since the account posts "Who wants to be hired?" beside it. `items/{id}` then gives the thread as one tree, each top-level comment a post under `children`.
- **The job stories**, `hnjobs`, one request a run: `search_by_date?tags=job`, the newest hundred under `hits`, Y Combinator companies' posts.

Measured 2026-10-18 over October 2026's thread (266 posts, `[VERIFIED]`) and the 13 job stories of the 30 days to 10-17:

| Field | Feed | Present | Read | Notes |
|---|---|---|---|---|
| `id`, `objectID` | thread, stories | 100% | yes | the identity |
| `text` | thread | 266 of 266, none deleted | **yes** | one HTML body. Its **first line**, to the first `<p>`, `<br>` or line break, is the header: the title, up to 200 characters, and the employer, place and workplace below. The whole is the description. Fastly's post ran its header into its prose with a bare line break |
| the header's first part | thread | where the line has a vertical bar | yes | the employer, any address in it taken out; else the line before its first dash |
| the header's later parts | thread | | yes | the location, still split at each vertical bar. The location rule leaves out what no place rule can name (company, role, pay), and closes an on-site or hybrid post in a place it cannot name (ADR-0057, `header_place_sources`) |
| the header's words | thread | remote 139, on site 60, hybrid 36, none 31 | yes | the workplace: remote wherever "remote" is said and not denied, else hybrid, else on site |
| `title` | stories | 100% | yes | "Coris (YC S22) Is Hiring Back End Engineer"; the employer is what comes before its batch or "is hiring" |
| `created_at` | both | 100% | yes | when posted, ISO with Z |
| `story_text` | stories | none of 13 | yes | the description where present; absent, the posting carried none |
| `url` | stories | 100% | no | the employer's page. The link is the post's or story's own page on Hacker News, which names the source (ADR-0063) |
| `author` | both | 100% | no | a person's account, stripped from every cassette |
| `children` of a post | thread | | no | replies, other people's comments, never part of the posting |

**What the chain keeps, read fresh:** 8 of the thread's 266 and 2 of the 13 stories. The thread lost 170 to the title rule, 51 to seniority, 33 to location (16 naming only places closed to him, 17 on site or hybrid in a place the rule cannot name), 2 to experience and 2 to authorisation. One post reads both ways, "Remote but Boston based only", and is kept, its remote word read as a remote option.

## Jobicy

ADR-0063's second wave, after Hacker News, built 2026-10-18. `jobicy.com/api/v2/remote-jobs`, Jobicy's public Jobs API, keyless, 1 to 200 a request, newest first, the last 7 days with a 3-hour delay, paged by `nextCursor` while `hasMore`. Read back to what is stored, about one page of 200 a run; a first walk read the week in 5 requests on 2026-10-18. An aggregator: its terms forbid redistribution, so its rows keep to the private store. Its terms, read 2026-10-18: "Polling a few times per day is normally sufficient and must not exceed once per hour"; "Do not present Jobicy listings as your own original job postings or remove source attribution". The employer's own application link costs $0.01 a posting with a key, which the scope floor excludes.

Measured over the 833 postings of 2026-10-12 to 10-18 `[VERIFIED]`:

| Field | Type | Present | Read | Notes |
|---|---|---|---|---|
| `id` | number | 100% | yes | the identity |
| `jobTitle` | string | 100% | yes | the title, its HTML entities read |
| `url` | string | 100% | yes | the posting's page on Jobicy, which names the source |
| `pubDate` | string | 100% | yes | ISO with an offset |
| `companyName` | string | 100% | yes | the employer |
| `jobGeo` | string | 100% | yes | the place: a country, several, a region or "Anywhere" |
| `jobLevel` | string | 100% | yes | the stated level: Senior 314, Director 304, Midweight 30, "Entry-Level, Junior" 15; "Any", 170, states none |
| `jobDescription` | string | 100% | **yes** | HTML; stripped from every cassette |
| `jobExcerpt`, `companyLogo` | string | 100% | no | stripped from every cassette |
| `jobType`, `jobIndustry` | list | 100% | no | the job type is not filtered on any source |
| `salaryMin`, `salaryMax`, `salaryCurrency`, `salaryPeriod` | | some | no | |

**Every posting is remote** by the feed's own scope; the workplace is read as remote. **What the chain keeps, read fresh:** 2 of 833. The title rule drops 719, seniority 75, the level rule 19, location 11, authorisation 4 and experience 3.

## RemoteOK

ADR-0063's second wave, after Jobicy, built 2026-10-18. `remoteok.com/api`, keyless, one request a run: a top-level array, its first element Remote OK's terms (`legal`, `last_updated`), then its newest postings, 99 on 2026-10-18, from 2026-08-12 to 10-17. The terms: "Please link back (with follow, and without nofollow!) to the URL on Remote OK and mention Remote OK as a source ... If you do not we'll have to suspend API access." Each row links to its Remote OK page and names it as its board. An aggregator, so its rows keep to the private store.

Measured over the 99 `[VERIFIED]`:

| Field | Type | Present | Read | Notes |
|---|---|---|---|---|
| `id` | string | 100% | yes | the identity |
| `position` | string | 100% | yes | the title |
| `url` | string | 100% | yes | the posting's page on Remote OK, which names the source |
| `date` | string | 100% | yes | ISO with an offset; `epoch` is the same instant |
| `company` | string | 100% | yes | the employer |
| `location` | string | 52 of 99 | yes | empty on 47, which says nothing; "Remote" 9 |
| `description` | string | 100% | **yes** | HTML; stripped from every cassette |
| `apply_url` | string | 100% | no | Remote OK's own redirect on all 99, not followed |
| `tags`, `salary_min`, `salary_max`, `verified`, `slug`, logos | | | no | |

**Every posting is remote** by the feed's own scope. **What the chain keeps, read fresh:** 6 of the 99; 7 on November's rules.

## We Work Remotely

ADR-0063's second wave, last, built 2026-10-19. `weworkremotely.com/remote-jobs.rss`, its all-jobs RSS, one request a run: the newest ten postings of each category, 88 on 2026-10-18, dated 2026-05-20 to 10-18. **RSS, not JSON:** fetched as text through the shared client (`get_text`) and decoded by the adapter into one object an item, so the run, the contract check and the stores treat it as any other source. Its terms: "Anyone can use the feed, all we ask is that you attribute the links back to We Work Remotely." Each row links to its page there and names it as its board. An aggregator, so its rows keep to the private store.

Measured over the 88 `[VERIFIED]`:

| Field | Present | Read | Notes |
|---|---|---|---|
| `guid` | 100% | yes | the posting's page, the same as `link` on 88 of 88; its last part is the identity |
| `title` | 100% | yes | "Company: Role" on 88 of 88: the employer before the first ": ", the title after |
| `link` | 100% | yes | the posting's page on We Work Remotely, which names the source |
| `pubDate` | 100% | yes | RFC 822 |
| `country` | 17 of 88 | yes | **the place where it names any**, each country a place of its own, its flag removed: the United States 11. The region beside it still says "Anywhere in the World" |
| `region` | 100% | yes | the place where no country is named: "Anywhere in the World" 86 of 88 |
| `description` | 100% | **yes** | HTML; stripped from every cassette |
| `state`, `skills`, `category`, `type`, `expires_at`, media | | no | `expires_at` is 30 days after `pubDate` |

**Every posting is remote** by the feed's own scope. **What the chain keeps, read fresh:** 1 of the 88. The title rule drops 76, seniority 9, experience 1 and location 1.

## Python.org

Research 0006 and ADR-0063's Changes of 2026-10-20, built 2026-10-20. `www.python.org/jobs/feed/rss/`, its newest 20 postings, one request a run, RSS fetched as text and decoded by the adapter, as We Work Remotely's is. Its robots rules leave `/jobs/` open, and its Legal Statements (2024-12-10) say nothing on automated reading. Each row links to the posting's page on Python.org and names it as its board. An aggregator, so its rows keep to the private store.

Measured over the 20 of 2026-10-20 `[VERIFIED]`:

| Field | Present | Read | Notes |
|---|---|---|---|
| `link` | 100% | yes | the posting's page on Python.org, `/jobs/<number>/`; the number is the identity |
| `guid` | 100% | no | equal to `link` on 20 of 20 |
| `title` | 100% | yes | "Role, Employer" on 20 of 20: the employer after the last ", ", with a legal form after its own comma kept with it ("ActivePrime, Inc.") |
| `description` | 100% | **yes** | its first line is the place, "Remote, Worldwide" or a city and country, which the adapter's `decode` makes a field of its own, `place`; the rest is HTML, stripped from every cassette |

**No date of any kind**: a dateless source, its postings ordered after every dated one and never dropped for age, as Manatal's are, the operator's decision of 2026-10-20. **What the chain keeps:** 7 of the 20 on today's rules and on November's, five roles: HFT Architecture's two, Micro1's, Gridnaut Recruiting's (an agency) and Evaboot's, listed three times. Seniority drops 6, location 3, title 2 and experience 2. Who reads: an engineer 1, an agency 1, the rest unsaid.

## Hasjob

*(2026-10-21: its board is out of `config/boards.json`, the operator's decision, before its first scheduled run. Read on his question: its site calls itself "The Hasgeek Job Board", Hasgeek a Bengaluru company; of its 17 postings 12 name an Indian city, one "Remote ( India )", and of the 4 "Anywhere" one is for Indian citizens on site and one for applicants based in India; none of the three the rules keep is one he can take. The adapter and its contract check stay, so it returns by one line.)*

Research 0006 and ADR-0063's Changes of 2026-10-20, built 2026-10-20. `hasjob.co/feed`, its Atom feed of its newest postings, one request a run, fetched as text and decoded by the adapter. Its terms (`/tos`) have no clause on automated reading, and its robots rules bar only its edit, confirm, withdraw and admin pages. Each row links to the posting's page on Hasjob and names it as its board. An aggregator, so its rows keep to the private store.

Measured over the 17 of 2026-10-20, dated 2026-09-21 to 10-19 `[VERIFIED]`:

| Field | Present | Read | Notes |
|---|---|---|---|
| `link` `href` | 100% | yes | the posting's page, `hasjob.co/<employer's domain>/<code>`; the code is the identity. Read from the XML before decoding, so declared as `CONSUMED_FEED` |
| `id` | 100% | no | equal to the link on 17 of 17 |
| `title` | 100% | yes | the role |
| `published` | 100% | yes | ISO 8601 with its offset |
| `location` | 100% | yes | as the poster wrote it: "Anywhere" 4, an Indian city 13; no country stated, so a city the place rules cannot name keeps its posting |
| `content` | 100% | **yes** | HTML whose first linked name is the employer's byline, on 17 of 17; stripped from every cassette |

**What the chain keeps:** none with its real date, since the feed's newest was already a day old; dated at its reading, as a daily poller sees it, 2 (Bharat Digital's fellowship and testAIng's AI and ML internship, both "Anywhere"), and 3 on November's rules (MuralWorksAI's voice AI developer, in Pune). The title rule drops 13 and seniority 2. Who reads: none says.

## Startup.jobs

Research 0006 and ADR-0063's Changes of 2026-10-20, built 2026-10-20. **Its keyed API, never its RSS feed**, which its general terms forbid copying "(including RSS feeds)" outside "content accessed through our API in accordance with the Startup Jobs API Terms of Service". `api.startup.jobs/v1/jobs`, `Authorization: Bearer <key>`, the repository secret `STARTUP_JOBS_API_KEY`; live jobs of the last 14 days, newest first, up to 50 a page, paged by `next_cursor` passed as `starting_after` while `has_more`; 20 requests a minute, so paced at one every 3.5 seconds by the shared client. Two boards, each a query its slug carries: `sj-workplace-remote` and `sj-country-pk`. Each row links to the URL the API supplies and names Startup.jobs as its board, as its API terms ask. An aggregator, so its rows keep to the private store. **Kept past the seven days its API terms set**, the operator's decision of 2026-10-20: like every source's, a posting is stored once, at first sight, and never refreshed.

Measured over the 8,225 remote and Pakistani jobs of 2026-10-06 to 10-19, read 2026-10-20 in 166 requests `[VERIFIED]`:

| Field | Present | Read | Notes |
|---|---|---|---|
| `id` | 100% | yes | an integer; the identity |
| `title` | 100% | yes | |
| `url` | 100% | yes | the posting's page on Startup.jobs, with the API's tracking parameters, kept as supplied |
| `published_at` | 100% | yes | ISO 8601, UTC |
| `company.name` | 100% | yes | the employer |
| `location.city`, `.state`, `.country` | partly | yes | joined as the place |
| `location.country_code` | 7,297 of 8,225 | yes | **the source's own country**, as Lever's: the United States 4,528 |
| `workplace_type` | 100% | yes | remote 8,186, on-site 32, hybrid 7 |
| `description_html` | 100% | **yes** | stripped from every cassette |
| `employment_type`, `roles`, `salary`, `company.slug` and the rest | | no | |

**What the chain keeps:** 35 with their real dates, 44 dated at their reading, as a daily poller sees them, and 61 on November's rules; 60 of the 61 remote with no country stated, so some may limit their region only in their text. The title rule drops 7,455, seniority 503, location 132, experience 66, authorisation 13 and the annotation-vendor rule 12. **About 585 remote jobs a day, so about 12 pages a run after its first**; a first walk back to the age limit is about 82 pages, past the run's cap of 80 once, which the run logs and warns of.

## JazzHR

Research 0007's table B, built 2026-12-23 on the operator's yes (Brief 22, item 9). `app.jazz.co/feeds/export/jobs/<company>`, the company's open postings as the XML JazzHR offers for job-board syndication, one request a run, fetched as text and decoded by the adapter. Its robots rules disallow only `/cb` for every crawler; JazzHR's own terms page did not resolve when read on 2026-12-23, and the career pages carry no terms, so under the access rule of 2026-12-22 it is allowed, recorded as unread. An employer board, so its rows go to the public data branch. One board: `10pearls`; Enterprise64, VentureDive and Digital Auxilius, read the same way, kept nothing and are not added.

Measured over 10Pearls' 33 postings of 2026-12-23 `[VERIFIED]`:

| Field | Present | Read | Notes |
|---|---|---|---|
| `id` | 100% | yes | `job_<YYYYMMDDhhmmss>_<code>`; the identity, and **its timestamp the date**, as UTC, meaning unconfirmed: the posting pages show no date to check it by, so the source is in `UNCONFIRMED_PUBLISHED` and the age rule never drops it |
| `status` | 100% | yes | "Open" on 33 of 33; any other is left out and counted |
| `title` | 100% | yes | |
| `url` | 100% | yes | the posting's page on `<company>.applytojob.com` |
| `city`, `state`, `country` | 100% | yes | joined as the place, as written |
| `description` | 100% | **yes** | stripped from every cassette |
| the feed's `company` | 1 a feed | yes | the employer; the board's alias when absent |
| `type`, `experience`, `department`, `buttons` and the rest | | no | `experience` ("Experienced", "Mid Level", "Senior Manager/Supervisor") is not read as a level: measured on no other company yet |

**What the chain keeps:** 1 of 33 read fresh, Karachi, Lahore and Islamabad; the title rule drops 26, experience 4, seniority 2.

## Jobgether

Research 0007's table C, built 2026-12-23 on the operator's yes (Brief 22, item 9): the one aggregator of that table the seat found worth a build. `jobgether.com/astroapi/ai/jobs.json?locations=<slug>&postedWithin=7&sort=date&limit=25`, the endpoint its robots rules allow by name, documented as "Intended for AI agents/assistants answering user job-search queries". No terms page was found on 2026-12-23, so under the access rule of 2026-12-22 it is allowed, recorded as no terms found. **One request a run:** the 25 newest offers for the board's location, posted within the age rule's week. About 8 a day were posted for Pakistan over the 30 days measured, so a run twice a day reads well inside its page; a burst past 25 in half a day would leave the rest unread, and the run log's count shows it. One board, `pakistan`. Each row links to the offer's page on Jobgether and names Jobgether as its board. An aggregator, so its rows keep to the private store, and its cassette is made up.

Measured over its newest 25 offers for Pakistan, read 2026-12-23 `[VERIFIED]`:

| Field | Present | Read | Notes |
|---|---|---|---|
| `id` | 25 | yes | the identity |
| `title` | 25 | yes | |
| `company` | 25 | yes | the employer |
| `url` | 25 | yes | the offer's page on Jobgether |
| `postedAt` | 25 | yes | ISO 8601, UTC; its docs call it the date shown on the offer page. If that is the day Jobgether took the offer in rather than the employer's, the date is later than the truth, so the age rule keeps more, never less |
| `location` | 25 | yes | regions and countries joined, as written ("Asia, South Asia, APAC, Pakistan") |
| `remote` | 25 | no | "Full Remote" on all 25 |
| `experience` | 18 | no | a band ("Junior (1-2 years)"): measured on no other source, so not read as a level |
| `contractType`, `jobFunctions`, `salaryRange` | | no | |
| description | none | | its offers carry none, so the description's rules see nothing and the display marks the row `No description` |

**What the chain keeps:** of its 247 offers for Pakistan posted 2026-11-23 to 12-23, read in 10 requests, 24 read fresh.

## What each API accepts

From each provider's own documentation, read 2026-10-02 `[outside this
repository]`. Rate limits are as documented.

**Greenhouse Job Board API**, public, no authentication, no documented rate
limit:

| Endpoint | Parameters | Used |
|---|---|---|
| `/v1/boards/<board>/jobs` | `content=true`: adds the description, departments and offices | **yes, with `content=true`** |
| `/v1/boards/<board>/jobs/<id>` | `questions=true`: the application form's `questions`, `location_questions`, `compliance`, `demographic_questions`. `pay_transparency=true`: `pay_input_ranges`, each with `min_cents`, `max_cents`, `currency_type`, `title`, `blurb` | no. One request per posting; whether these boards publish pay ranges is unmeasured |
| `/v1/boards/<board>/offices`, `/departments` | `render_as=list` or `tree` | no |
| `/v1/boards/<board>/sections`, `/education/degrees`, `/disciplines`, `/schools` | `term`, `page` | no |
| `/v1/boards/<board>` | none | no |

**Lever Postings API**, public. Rate limit documented only for applying, 2 a
second:

| Endpoint | Parameters | Used |
|---|---|---|
| `/v0/postings/<site>` | `mode` (json, iframe, html), `skip`, `limit`, and filters `location`, `commitment`, `team`, `department`, `level`, plus `group` | **yes, `mode=json`, unfiltered** |
| `/v0/postings/<site>/<id>` | none | no |

**Himalayas**, public. Rate-limited, 429 past the limit. Its terms ask that a
user link back to the posting and name Himalayas as the source, and not
submit its jobs to third-party aggregators (ADR-0020 keeps its rows private
regardless).

| Endpoint | Parameters | Used |
|---|---|---|
| `/jobs/api` (browse) | `cursor`, `limit` (at most 20), `offset` (deprecated) | **yes: one page on each walk for ADR-0053's agreement check** |
| `/jobs/api/search` | `q`, `country`, `worldwide`, `exclude_worldwide`, `seniority`, `employment_type`, `company`, `timezone`, `sort` (relevant, recent, salaryAsc, salaryDesc, nameAToZ, nameZToA, jobs), `page` | **yes: `country=Pakistan`, `sort=recent`, `page`** |

**Its documentation says the data "is cached every 24 hours".** Observed
otherwise on 2026-09-30: the search held a posting less than three hours old
(the Brief 8 log). Its job object documents `timezoneRestriction` and
`category`; the response carries `timezoneRestrictions` and `categories`,
and `seniority`, which the documentation does not list.

**Pushing a filter down is a decision, not a parameter.** `seniority` and
`employment_type` on the search would drop postings before they are seen.
ADR-0053 allows that only for a predicate duplicating one of the pipeline's
own recorded rules, and only while its agreement with that rule is checked.
Reading the field from the response keeps every posting observable
(ADR-0005), at no extra request.

## What is fetched and not used, worth deciding on

Ordered by what each would change. Reading a field means deciding what it
means and what happens when it is absent.

**Decided 2026-10-02:**
- **Himalayas `seniority` is read.** The level rule keeps a posting when any
  level it states is Entry-level or Mid-level, the operator's option A
  (`config/eligibility.json`). Over the 809 saved postings it takes the kept
  count from 67 to 34. *(2026-10-17: the configuration names the levels that
  drop instead, Senior, Manager, Director and Executive, and a posting is
  dropped only when every level it states is one of them; on Himalayas' six
  the verdicts are the same. Workable's `experience` is read the same way, so
  its Entry level, Associate and Mid-Senior level are kept and Director
  drops: over its 47 stored postings no verdict changes, every one already
  dropped by the title or seniority rule. Senior leaves the list on
  2026-11-01, Brief 13.)*
- **Job type is not filtered, on any source.** Interns, contract, part-time,
  temporary and volunteer roles are all kept: the operator, "volunteer might
  be a good opportunity and can become a stepping stone".
- **Time zones are not filtered.** He works US hours remotely.
- **Each source's structured place, and its stated workplace, are read**, the
  operator's go. Where every part of the location text is a place the rule
  cannot name, Lever's `country` and Greenhouse's `offices` and `Country`
  field decide, and only ever to close. A stated on-site or hybrid workplace,
  Lever's `workplaceType` or a Greenhouse `Work Type` field, makes a Pakistani
  city other than Karachi on site under D13; a stated remote workplace adds
  nothing. Measured with the code over the saved postings: 67 kept postings
  now dropped, 42 Lever and 25 Greenhouse, and none newly kept. The only ones
  naming Pakistan are six Islamabad roles whose field says hybrid, which D13
  drops.

- **The description is read**, on all three sources, for what stops him
  applying even when every other rule passes a posting: the operator, "high
  time that we use the description". Greenhouse's `content`, Lever's
  `description`, `lists` and `additional`, Himalayas' `description`.
  `src/description.py` reads each once, at normalisation, and the row keeps
  only what it derives: the years asked, the place names a requirement
  names, and an on-site flag. His answers the same evening:
  - **Experience:** "3 or 3+ is the max accepted years"; a preferred figure
    over it is out like a required one, "5+ years preferred is already
    out". A range counts by its low end.
  - **Authorisation:** a right to work, citizenship or residence required
    only in places closed to him drops the posting, his "work permit of us
    required". "No visa sponsorship" is never read as a requirement: on a
    role open worldwide it says only that no one is relocated, and he wants
    those roles.
  - **On site:** a description saying the role is on site counts as a
    stated workplace where the source states none, so D13 drops it outside
    Karachi.

  Each phrase was measured over the 1,708 postings saved by then before it
  was switched on; the log of 2026-10-02, its night section, has every count
  and the sentences behind each guard. Over those postings the rules read
  years in 883, a required place in 17 and on-site work in 34. Of the 50 the
  chain kept apart from age, 7 now drop: 6 asking 5 or more years, and 1
  Lahore role whose description says it is on site. None is newly kept.

**Open:**
1. **Salary**, on Himalayas 15.9% and Lever 12.7%. Greenhouse's
   `pay_transparency` costs a request per posting, rate unmeasured.
2. **Greenhouse `internal_job_id`**, to group one job's city copies exactly.
3. **Security clearance in the description.** Not read: 6 mentions in the
   1,708, two of them saying it is not required and one in a legal sense. A
   US citizenship requirement, which a US clearance implies, is read.

## Inventorying a new source

So a new source is measured the same way, before its adapter decides what to
read:
1. **Save its responses whole.** For an adapted source D11 already does this,
   privately. For a probe, keep the saved response out of the repository
   (`raw_responses/` is gitignored).
2. **Count every field** over every posting: JSON type, share present and not
   empty, one level of nesting, and whether the adapter names it. The script
   in the log of 2026-10-02 does this for the full branch's format.
3. **Read the provider's documentation** for every endpoint and parameter,
   and tag it as outside this repository. Compare it with the response: on
   Himalayas the two disagree on three field names.
4. **Look for the operator's questions first:** a publication date (Measure
   A), a stated level or years, location and remote flags, salary.
5. **Add its section here**, with the counts, and a Changes row.

## The thirteen probed platforms

Not adapted. Fields measured once, to decide adapter order (ADR-0029). Small
samples: treat as a guide to what exists, not as population rates.

| Platform | Postings | Publication date | Structured fields worth having |
|---|---|---|---|
| Ashby | 21 | `publishedAt` 100% | `isRemote` 100%, `workplaceType` 100%, `employmentType` 100%, `secondaryLocations` 47.6%, `address` 81% |
| Workable | 12 | `published_on` 100% | **`experience` 41.7%**, `education` 50%, `telecommuting` 100%, `country` 100%, `locations` 100% |
| SmartRecruiters | 9 | `releasedDate` 100% | **`experienceLevel` 100%**, as `{id: entry_level, label: Entry Level}`. Also `typeOfEmployment`, `industry`, `function`, `customField` |
| Breezy | 191 | `published_date` 100% | `location` and `locations` 100%, `type` 100%, `salary` 99.5% |
| Pinpoint | 4 | in RSS, not JSON | `workplace_type` 100%, `employment_type` 100%, `location` 100%, structured `skills_knowledge_expertise` |
| BambooHR | 771 | detail request per posting | `atsLocation`, `locationType`, `employmentStatusLabel`, all on the 0.4% that are detail responses |
| Manatal | 27 | **none, any field** | `city`, `country`, `location_display` 100%; `state` 7.4%. ADR-0007's material case |
| Workday | 28 | `startDate` 28.6%, `postedOn` 100% as "Posted 5 Days Ago" | `timeType` 100%, `locationsText` 100% |
| Zoho Recruit | 1 | `Date_Opened` 100% | **`Work_Experience` 100%, as "1-3 years"**, `Remote_Job` bool, `City`, `State`, `Country`, `Job_Type` |
| Dover | 200 | `date_posted` 50% | `workplace_type` 100%, `locations` 100% with `location_type: REMOTE`. Dropped by ADR-0029 |
| JazzHR, Freshteam, iCIMS | see logs | per-posting HTML only | not inventoried here; the saved probes are HTML, not JSON |

## History: the measurement of 2026-09-17

From the 84 responses saved by the spikes of 2026-09-11 to 09-16, before
`?content=true` and before Himalayas moved to search. Kept as measured.

### Greenhouse, adapted. 1840 postings, 9 boards

| Field | Type | Populated | Read | Note |
|---|---|---|---|---|
| `id` | int | 100% | yes | identity |
| `title` | string | 100% | yes | |
| `absolute_url` | string | 100% | yes | canonical URL, given not constructed |
| `location` | object | 100% | yes | `.name`, one free-text string |
| `company_name` | string | 100% | yes | ADR-0026 provenance `payload` |
| `first_published` | string | 100% | yes | ISO-8601 with offset. Measure A's field |
| `updated_at` | string | 100% | **no** | deliberately. ADR-0018 bars it: bulk-stamped, 16 of 21 Careem postings share one instant |
| `data_compliance` | list[object] | 100% | no | GDPR flags |
| `language` | string | 100% | no | |
| `internal_job_id` | int | 99.8% | no | |
| `requisition_id` | string | 99.8% | no | |
| `metadata` | list[object] | 37.4% | **no** | **the experience lead.** Carries "Workday P Level" on the Veeam board, a grade code, on 242 postings |
| `education` | string | 20.0% | no | a requirement flag, not a value |
| `content` | string | 13.2% | no | description HTML. ADR-0011 keeps it off the branch |
| `departments` | list[object] | 13.2% | no | |
| `offices` | list[object] | 13.1% | **no** | structured office locations, richer than `location.name` |
| `employment` | string | 0.3% | no | |
| `application_deadline` | null | 0% | yes | read, never populated in this corpus |
| `ai_disclaimer`, `ai_opt_out_request_url`, `include_ai_disclaimer` | null | 0% | no | present in the schema, empty everywhere |

### Lever, adapted. 92 postings, 2 boards

| Field | Type | Populated | Read | Note |
|---|---|---|---|---|
| `id` | string | 100% | yes | identity |
| `text` | string | 100% | yes | the title |
| `hostedUrl` | string | 100% | yes | canonical URL |
| `categories` | object | 100% | yes | `.location` only |
| `createdAt` | int | 100% | yes | epoch ms. Meaning still unconfirmed, ADR-0026 |
| `workplaceType` | string | 100% | **no** | `"remote"`. A structured remote flag, unused |
| `country` | string | 100% | **no** | ISO-2. Unused |
| `applyUrl` | string | 100% | no | |
| `description`, `descriptionBody`, `descriptionPlain`, `descriptionBodyPlain` | string | 90 to 100% | no | ADR-0011 |
| `lists` | list[object] | 100% | no | responsibilities and requirements, structured |
| `additional`, `additionalPlain` | string | 60.9% | no | |
| `opening`, `openingPlain` | string | 56.5% | no | |
| `salaryRange` | object | 22.8% | no | min, max, currency, interval |
| `salaryDescription`, `salaryDescriptionPlain` | string | 2.2% | no | the two keys ADR-0026's first enumeration missed |

**No employer field**, which is why ADR-0026 derives it from the slug with
provenance recorded.

### Himalayas, adapted, aggregator. 146 postings, 91 unique

| Field | Type | Populated | Read | Note |
|---|---|---|---|---|
| `guid` | string | 100% | yes | identity, a URL |
| `title` | string | 100% | yes | |
| `companyName` | string | 100% | yes | |
| `applicationLink` | string | 100% | yes | |
| `pubDate` | int | 100% | yes | epoch seconds |
| `expiryDate` | int | 100% | yes | epoch seconds. The only source with a real expiry |
| `locationRestrictions` | list[string] | 82.9% | yes, lossily | country allowlist. The adapter joins the first three into the `location` string |
| `seniority` | list[string] | 100% | **no** | **`["Mid-level", "Senior"]`. Stated seniority, on the one source that gives it** |
| `timezoneRestrictions` | list[number] | 100% | **no** | UTC offsets the role accepts. A second eligibility axis |
| `employmentType` | string | 100% | no | `"Full Time"` |
| `excerpt` | string | 100% | no | |
| `salaryPeriod` | string | 100% | no | |
| `categories` | list[string] | 98.6% | no | role tags |
| `companyLogo` | string | 91.8% | no | |
| `parentCategories` | list[string] | 62.3% | no | `["Developer"]` |
| `currency` | string | 58.2% | no | |
| `minSalary`, `maxSalary` | int | 43.8% | no | |
| `companySlug` | string | 100% | no | |
| `description` | string | 100% | no | ADR-0011, and ADR-0020 keeps aggregator rows local anyway |

**The restriction lists are shorter than they look.** Across 91 unique
postings: 74 carry a non-empty list, 17 carry an empty list, none is absent.
Median length 1, 90th percentile 2, maximum 73. **Only 2 of 74 lists exceed
three entries**, so the adapter's cut at three loses information on two
postings, not on most of them.

**None of the 74 lists names Pakistan.** On this corpus, the reachability
answer for the operator is 74 excluded, 17 unstated.

### What it ranked, 2026-09-17

Ordered by what each would change, not by effort.

1. **Himalayas `seniority`.** Stated seniority on 100% of its postings, while
   ADR-0032 infers it from title words. A source that states the thing the
   rule guesses should not be guessed at. It is also the only place the
   seniority rule could be checked against an independent signal.
2. **Himalayas `timezoneRestrictions`.** 100% populated, an eligibility axis
   no ATS board offers, and directly relevant to whether a role is workable
   from Pakistan.
3. **Lever `workplaceType` and `country`.** Both 100%. A remote flag and a
   country, where today the pipeline reads only a free-text location.
4. **Greenhouse `metadata`.** 37.4% overall, and the only structured level
   information any employer board gives. Weak, per the 2026-09-17 check: one
   board of nine, a grade code, no years.
5. **Greenhouse `offices`.** 13.1%, structured locations beside the free-text
   one.
6. **Zoho `Work_Experience`**, when its adapter exists. *(2026-10-17:
   SmartRecruiters' `experienceLevel` is read, as the stated level. It is a
   level, not a number of years, so the experience rule still reads the
   description.)*

Nothing here is a decision. Reading a field means deciding what it means and
what happens when it is absent, and each of these deserves that separately.

## Changes

| Date | Change | Reason |
|---|---|---|
| 2026-10-19 | We Work Remotely's section added: its RSS decoded, the countries it names read as the place before the region, what the chain keeps read fresh | Its adapter is built, ADR-0063's second wave, last |
| 2026-10-18 | RemoteOK's section added: its one array, its terms, every field counted over 99 postings, what the chain keeps read fresh | Its adapter is built, ADR-0063's second wave |
| 2026-10-18 | Jobicy's section added: its paged feed, every field counted over 833 postings, its terms, what the chain keeps read fresh | Its adapter is built, ADR-0063's second wave |
| 2026-10-18 | Hacker News' section added: the Who is hiring thread found then read, its post's first line as title, employer, place and workplace, and the job stories; what the chain keeps read fresh | Its adapters are built, ADR-0063's second wave, first |
| 2026-10-17 | Ashby's section added: its one endpoint, every field counted over 33 postings, `publishedAt`'s first value kept by the store, the secondary locations read as places of their own; Ashby added to the experience table as stating no level | Its adapter is built, ADR-0059's fourth platform, the operator's go of 2026-10-17 |
| 2026-10-17 | SmartRecruiters' section added: its list and detail endpoints, every field counted over 20 postings and two details, `releasedDate` trusted on the operator's decision, `experienceLevel` read as the stated level | Its adapter is built, ADR-0059's third platform |
| 2026-10-17 | Workable's `experience` marked read, its counts over the 47 saved postings added to the experience table, and the level rule's turn to a list of the levels that drop noted under "Decided" | The Senior change's build, Brief 13 item 3 |
| 2026-10-08 | Workable's section added: its documented endpoint and the redirect it answers with, every field counted over 78 postings, the spec's two link fields found reversed | Its adapter is built, ADR-0059's second platform by its rule |
| 2026-10-07 | Manatal's section added: the career site's endpoint, every field counted over 393 postings, no date and no workplace field, unstable pages | Its adapter is built, ADR-0059's first platform by measured yield, on the endpoint the operator accepted that day |
| 2026-10-02, night | The description is read, on the operator's answers: the fields each adapter now reads are marked, the "Open" description item moved to "Decided" with its measured effect, and security clearance added as open. Himalayas `seniority`, read since the evening's level rule, was still marked unread in two tables and in the experience section: corrected | His thresholds arrived; the seniority rows were stale since `d5dda62`, the implementing seat's miss |
| 2026-10-02 | Re-measured over the 1,695 postings saved whole since 2026-09-26, on what the pipeline fetches now: Greenhouse with descriptions, Himalayas' Pakistan search. Added: where each source states experience, the Himalayas job page mapped to its API fields, every endpoint and parameter each API documents, the unused fields re-ranked, and the procedure for a new source. The 2026-09-17 tables kept as history | The operator asked for every field each source gives, experience above all, after seeing senior Himalayas roles in his table, and for it to be repeatable as sources are added. Two of the 09-17 tables no longer described the requests made |
| 2026-09-17 | File created. Twenty-three platform inventories from the 84 saved responses, with read and unread marked for the three adapted platforms | The architecture chat asked for it, on the rule that everything fetched should be used. Himalayas' `locationRestrictions` prompted it; measuring showed the adapter does read that field, lossily, and that the more valuable unread field is `seniority`, stated on every posting while the pipeline infers it from titles |
