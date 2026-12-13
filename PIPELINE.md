{% extends "base.html" %}
{% block title %}System Architecture{% endblock %}
{% block content %}
<div class="architecture-page">
<div class="page-heading">
<div>
<div class="eyebrow">PALAYTRACK DOCUMENTATION</div>
<h1>System Architecture</h1>
<p>Actual application components, data flows, permissions, and deployment configuration.</p>
</div>
</div>

<section aria-label="Status legend" class="architecture-status">
<span class="status-chip"><span class="status-dot"></span>Live — implemented and available</span>
<span class="status-chip inactive"><span class="status-dot"></span>Inactive — not currently active</span>
<span class="status-chip simulated"><span class="status-dot"></span>Simulated — illustrative only</span>
<span class="status-chip planned"><span class="status-dot"></span>Planned — not implemented yet</span>
</section>

<section class="architecture-grid" aria-label="System overview">
<article class="architecture-card">
<h2>System Overview</h2>
<p><strong>PalayTrack</strong> is a role-aware rice farm yield management application for farmers, rice fields, cropping seasons, harvest records, input costs, notifications, and production analytics.</p>
<p>The application is implemented with Flask and Jinja templates. It currently has no external application API integrations.</p>
</article>
<article class="architecture-card">
<h2>Actual Roles</h2>
<ul>
<li><strong>Administrator:</strong> full management and account administration.</li>
<li><strong>Staff:</strong> management operations except administrator-only account and delete actions.</li>
<li><strong>Farm Owner:</strong> data scoped to the linked farmer and its farms.</li>
</ul>
</article>
<article class="architecture-card">
<h2>Authentication Status</h2>
<p><strong>Live:</strong> Flask-Login, Werkzeug password hashing, CSRF protection, session invalidation, and role checks.</p>
<p><strong>Inactive:</strong> external identity providers and third-party authentication.</p>
</article>
</section>

<section class="architecture-card" aria-labelledby="layers-heading">
<h2 id="layers-heading">Application Layers</h2>
<div class="architecture-table-wrap">
<table class="architecture-table">
<thead>
<tr><th>Layer</th><th>Actual components</th><th>Communication</th><th>Status</th></tr>
</thead>
<tbody>
<tr>
<td><strong>Frontend</strong></td>
<td>Jinja HTML templates, Bootstrap 5, shared CSS, locally stored static images, inline SVG icons, and browser form posts.</td>
<td>Requests Flask routes through URLs and posts form/CSRF data.</td>
<td><span class="status-chip"><span class="status-dot"></span>Live</span></td>
</tr>
<tr>
<td><strong>Backend</strong></td>
<td>Flask blueprints in <code>app/routes.py</code>, Flask-Login, analytics service, chart service, and CSV import/export routes.</td>
<td>Validates requests, applies role visibility, calls SQLAlchemy, and renders Jinja responses.</td>
<td><span class="status-chip"><span class="status-dot"></span>Live</span></td>
</tr>
<tr>
<td><strong>Data</strong></td>
<td>SQLite through Flask-SQLAlchemy; SQLAlchemy models for User, Farmer, Farm, Season, FarmRecord, InputCost, Notification, UserPreference, and SystemSetting.</td>
<td>SQLAlchemy sessions read and commit application data.</td>
<td><span class="status-chip"><span class="status-dot"></span>Live</span></td>
</tr>
<tr>
<td><strong>Processing</strong></td>
<td>Pandas and Matplotlib generate analytics data and chart images. CSV is parsed with Python's standard <code>csv</code> module.</td>
<td>Backend services receive SQLAlchemy records and return summary values or rendered chart data.</td>
<td><span class="status-chip"><span class="status-dot"></span>Live</span></td>
</tr>
<tr>
<td><strong>Hosting / Delivery</strong></td>
<td><code>run.py</code> supports local binding or production environment fallback; <code>Procfile</code> defines Gunicorn. Production deployment and a live URL are not verified.</td>
<td>Browser → host/process → Gunicorn or local Flask server → Flask application.</td>
<td><span class="status-chip planned"><span class="status-dot"></span>Planned</span></td>
</tr>
<tr>
<td><strong>External APIs</strong></td>
<td>None currently integrated.</td>
<td>No external application API call exists in the inspected source.</td>
<td><span class="status-chip inactive"><span class="status-dot"></span>Inactive</span></td>
</tr>
<tr>
<td><strong>REST/JSON API</strong></td>
<td>Server-rendered HTML routes and CSV import/export only.</td>
<td>No JSON endpoints or OpenAPI specification exist.</td>
<td><span class="status-chip inactive"><span class="status-dot"></span>Inactive</span></td>
</tr>
</tbody>
</table>
</div>
</section>

<section class="architecture-card" style="margin-top:16px" aria-labelledby="pipeline-heading">
<h2 id="pipeline-heading">Actual Processing Pipeline</h2>
<div class="architecture-flow" aria-label="Processing pipeline stages">
<div class="flow-node"><strong>1. Browser input</strong><span>Login, harvest forms, filters, or uploaded CSV.</span></div>
<div class="flow-node"><strong>2. Flask validation</strong><span>CSRF, login state, role checks, and form/date/value validation.</span></div>
<div class="flow-node"><strong>3. SQLAlchemy</strong><span>Scoped queries or create/update operations in SQLite.</span></div>
<div class="flow-node"><strong>4. Processing</strong><span>Analytics summaries, weighted yield, totals, and chart generation.</span></div>
<div class="flow-node"><strong>5. Response</strong><span>Jinja page, notification, CSV download, redirect, or flash message.</span></div>
</div>
<details>
<summary>View Mermaid source</summary>
<pre class="mermaid-source"><code class="language-mermaid">flowchart LR
A[Browser: login, harvest form, filters, or CSV] --> B[Flask route and CSRF validation]
B --> C[Role and session authorization]
C --> D[SQLAlchemy query or commit]
D --> E[SQLite: rice farm records and costs]
E --> F[Analytics and chart services]
F --> G[Jinja response, CSV download, or redirect]</code></pre>
</details>
<p>The CSV pipeline reads UTF-8 CSV fields, validates required headers and values, resolves or creates related Farmer, Farm, Season, and FarmRecord rows, creates an optional InputCost, and commits through a transaction. The analytics pipeline scopes records by role, then uses database queries and the analytics service to calculate totals and chart summaries.</p>
</section>

<section class="architecture-grid" aria-label="Runtime flows">
<article class="architecture-card">
<h2>Login and Authorization Flow</h2>
<ol>
<li>User opens <code>/login</code>; GET renders the login form.</li>
<li>The POST handler reads username and password and loads the matching active User.</li>
<li>Werkzeug password hashing verifies the stored password hash.</li>
<li>Successful login creates the Flask-Login session and stores session generation.</li>
<li>Protected routes check login state; role-required routes compare the current role.</li>
<li>Farm Owners receive farm and record queries scoped to their linked farmer.</li>
<li>Logout requires POST and CSRF, clears the session, and redirects to login.</li>
</ol>
</article>
<article class="architecture-card">
<h2>Harvest Record Creation Flow</h2>
<ol>
<li>Administrator or Staff submits <code>/records/add</code> as POST with CSRF.</li>
<li>The route loads the selected Farm and Season.</li>
<li>Planting and harvest dates are parsed; harvest kilograms must be finite and zero or greater.</li>
<li>A new FarmRecord is committed to SQLite.</li>
<li>The route creates an administrator notification for the saved record.</li>
<li>The user is redirected to the paginated, searchable Harvest Records page.</li>
</ol>
</article>
</section>

<section class="architecture-card" aria-labelledby="evidence-heading">
<h2 id="evidence-heading">AI Slop vs. Engineered — Evidence Comparison</h2>
<p><strong>Authenticity status:</strong> No genuine AI-Slop source or screenshots were found. The older backup is retained only as an older functional baseline and is not identified as AI-Slop.</p>
<div class="architecture-grid" style="margin-top:0">
<article class="evidence-placeholder">
<strong>Before evidence</strong>
Unavailable. No authentic original screenshots or historical test output were found.
</article>
<article class="evidence-placeholder">
<strong>Engineered evidence</strong>
Genuine screenshots of the current running Dashboard and Harvest Records pages were captured at 1366 × 768 and 390 × 844 using isolated fictional demonstration data.
</article>
<article class="evidence-placeholder">
<strong>Evidence files</strong>
<a href="{{ url_for('static', filename='evidence/ai-slop-vs-engineered/evidence-notes.md') }}">Evidence notes</a><br>
<a href="{{ url_for('static', filename='evidence/ai-slop-vs-engineered/test-comparison.md') }}">Test comparison</a><br>
<a href="{{ url_for('static', filename='evidence/ai-slop-vs-engineered/ai_slop_comparison.md') }}">Complete comparison</a>
</article>
</div>
<div class="architecture-table-wrap" style="margin-top:16px">
<table class="architecture-table">
<thead><tr><th>Criterion</th><th>AI-Slop / original</th><th>Engineered implementation</th></tr></thead>
<tbody>
<tr><td>Code Structure</td><td>Not Verified</td><td>Flask package separated into routes, models, templates, static assets, and services.</td></tr>
<tr><td>Readability</td><td>Not Verified</td><td>Named modules and shared Jinja layout; no measured baseline comparison.</td></tr>
<tr><td>Validation</td><td>Not Verified</td><td>CSRF, role, date/value, finite/negative harvest, and CSV checks; verified by current tests.</td></tr>
<tr><td>Error Handling</td><td>Not Verified</td><td>403, 404, and 500 templates plus route guards and flash responses.</td></tr>
<tr><td>Security</td><td>Not Verified</td><td>Flask-Login, password hashes, role decorators, CSRF, secure production-cookie settings.</td></tr>
<tr><td>Accessibility</td><td>Not Verified</td><td>Semantic templates and labels exist; no automated baseline or current accessibility scan is recorded.</td></tr>
<tr><td>Responsiveness</td><td>Not Verified</td><td>Current Dashboard and Harvest Records rendered at 1366 × 768 and 390 × 844.</td></tr>
<tr><td>Performance</td><td>Not Verified</td><td>No benchmark or load test was run.</td></tr>
<tr><td>Tests</td><td>Not Verified</td><td>31 passed, 3 SQLAlchemy Query.get legacy warnings; tests use in-memory SQLite.</td></tr>
<tr><td>Documentation</td><td>Not Verified</td><td>README, architecture documentation, evidence notes, backup records, and this section.</td></tr>
</tbody>
</table>
</div>
<h3 style="margin-top:16px">Current evidence screenshots</h3>
<div class="architecture-grid" style="margin-top:8px">
<figure style="margin:0"><strong>Dashboard, 1366 × 768 CSS viewport</strong><br><img src="{{ url_for('static', filename='evidence/ai-slop-vs-engineered/engineered/dashboard-desktop-1366x768.png') }}" alt="Engineered Dashboard at 1366 by 768 viewport" style="width:100%;height:auto;border:1px solid #e8ebdf;border-radius:8px;margin-top:8px"></figure>
<figure style="margin:0"><strong>Dashboard, 390 × 844 CSS viewport</strong><br><img src="{{ url_for('static', filename='evidence/ai-slop-vs-engineered/engineered/dashboard-mobile-390x844.png') }}" alt="Engineered Dashboard at 390 by 844 viewport" style="width:100%;height:auto;border:1px solid #e8ebdf;border-radius:8px;margin-top:8px"></figure>
<figure style="margin:0"><strong>Harvest Records, 1366 × 768 CSS viewport</strong><br><img src="{{ url_for('static', filename='evidence/ai-slop-vs-engineered/engineered/harvest-records-desktop-1366x768.png') }}" alt="Engineered Harvest Records at 1366 by 768 viewport" style="width:100%;height:auto;border:1px solid #e8ebdf;border-radius:8px;margin-top:8px"></figure>
<figure style="margin:0"><strong>Harvest Records, 390 × 844 CSS viewport</strong><br><img src="{{ url_for('static', filename='evidence/ai-slop-vs-engineered/engineered/harvest-records-mobile-390x844.png') }}" alt="Engineered Harvest Records at 390 by 844 viewport" style="width:100%;height:auto;border:1px solid #e8ebdf;border-radius:8px;margin-top:8px"></figure>
</div>
</section>
</div>
{% endblock %}
