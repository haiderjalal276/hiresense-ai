import { useMemo, useState } from "react";
import {
  AlertCircle,
  BarChart3,
  BriefcaseBusiness,
  CheckCircle2,
  FileText,
  Loader2,
  MapPin,
  Sparkles,
  UploadCloud,
} from "lucide-react";

import { analyzeResume } from "./api";

const SKILL_GROUP_LABELS = {
  technical_skills: "Technical Skills",
  tools: "Tools",
  frameworks: "Frameworks",
  soft_skills: "Soft Skills",
  certifications: "Certifications",
  domain_skills: "Domain Skills",
};

function App() {
  const [file, setFile] = useState(null);
  const [location, setLocation] = useState("");
  const [includeJobs, setIncludeJobs] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const hasJobSearch = includeJobs || Boolean(result?.recommended_jobs);

  async function handleSubmit(event) {
    event.preventDefault();

    if (!file) {
      setError("Please upload a PDF or TXT resume first.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const data = await analyzeResume(file, includeJobs, location);
      setResult(data);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="app-shell">
      <section className="hero">
        <nav className="topbar">
          <div className="brand">
            <span className="brand-mark">
              <BarChart3 size={22} />
            </span>
            <span>HireSense</span>
          </div>
          <span className="status-pill">
            <CheckCircle2 size={16} />
            Backend Ready
          </span>
        </nav>

        <div className="hero-grid">
          <div className="hero-copy">
            <p className="eyebrow">AI Resume Analyzer & Job Matcher</p>
            <h1>Understand a resume and find matching roles in one flow.</h1>
            <p className="hero-text">
              Upload a PDF or TXT resume, classify the career category, extract
              skills, and optionally search live job recommendations.
            </p>
          </div>

          <UploadPanel
            file={file}
            setFile={setFile}
            location={location}
            setLocation={setLocation}
            includeJobs={includeJobs}
            setIncludeJobs={setIncludeJobs}
            loading={loading}
            onSubmit={handleSubmit}
          />
        </div>
      </section>

      <section className="content">
        {loading && (
          <div className="notice loading">
            <Loader2 className="spin" size={20} />
            Analyzing resume...
          </div>
        )}

        {error && (
          <div className="notice error">
            <AlertCircle size={20} />
            {error}
          </div>
        )}

        {!result && !loading && (
          <FeatureGrid />
        )}

        {result && (
          <Results result={result} includeJobs={hasJobSearch} />
        )}
      </section>
    </main>
  );
}

function UploadPanel({
  file,
  setFile,
  location,
  setLocation,
  includeJobs,
  setIncludeJobs,
  loading,
  onSubmit,
}) {
  return (
    <form className="upload-card" onSubmit={onSubmit}>
      <label className="file-drop">
        <UploadCloud size={34} />
        <strong>{file ? file.name : "Upload Resume"}</strong>
        <span>PDF or TXT, one resume at a time</span>
        <input
          type="file"
          accept=".pdf,.txt,application/pdf,text/plain"
          onChange={(event) => setFile(event.target.files?.[0] || null)}
        />
      </label>

      <label className="field">
        <span>Target Location</span>
        <div className="input-icon">
          <MapPin size={17} />
          <input
            type="text"
            placeholder="e.g. Chicago, New York, London UK"
            value={location}
            onChange={(event) => setLocation(event.target.value)}
          />
        </div>
      </label>

      <label className="toggle-row">
        <span>Include job recommendations</span>
        <input
          type="checkbox"
          checked={includeJobs}
          onChange={(event) => setIncludeJobs(event.target.checked)}
        />
        <span className="toggle-visual" aria-hidden="true" />
      </label>

      <button className="primary-button" type="submit" disabled={loading}>
        {loading ? <Loader2 className="spin" size={18} /> : <Sparkles size={18} />}
        {loading ? "Analyzing..." : "Analyze Resume"}
      </button>
    </form>
  );
}

function FeatureGrid() {
  const features = [
    ["Category Prediction", "Predicts the resume category using the trained classifier."],
    ["Skill Extraction", "Uses Gemini when available, with a safe fallback."],
    ["Job Matching", "Searches live jobs when recommendations are enabled."],
    ["Skill Gap Analysis", "Scores jobs with matched and possible missing skills."],
  ];

  return (
    <div className="feature-grid">
      {features.map(([title, text]) => (
        <article className="feature-card" key={title}>
          <Sparkles size={20} />
          <h3>{title}</h3>
          <p>{text}</p>
        </article>
      ))}
    </div>
  );
}

function Results({ result, includeJobs }) {
  return (
    <div className="results-grid">
      <ResumeSummary result={result} />
      <TopPredictions predictions={result.top_predictions || []} />
      <SkillsCard skills={result.skills || {}} />
      <JobRecommendations result={result} includeJobs={includeJobs} />
    </div>
  );
}

function ResumeSummary({ result }) {
  return (
    <section className="card summary-card">
      <div className="card-title">
        <FileText size={20} />
        <h2>Resume Summary</h2>
      </div>
      <div className="summary-list">
        <InfoRow label="Filename" value={result.filename} />
        <InfoRow label="File Type" value={result.file_type?.toUpperCase()} />
        <InfoRow label="Text Length" value={result.text_length?.toLocaleString()} />
        <InfoRow label="Predicted Category" value={result.predicted_category} strong />
        {result.skills_source && (
          <InfoRow label="Skills Source" value={result.skills_source} />
        )}
      </div>
    </section>
  );
}

function TopPredictions({ predictions }) {
  return (
    <section className="card">
      <div className="card-title">
        <BarChart3 size={20} />
        <h2>Top Predictions</h2>
      </div>
      <div className="prediction-list">
        {predictions.map((item) => {
          const score = item.normalized_score ?? item.score ?? 0;
          const percent = Math.round(score * 100);
          return (
            <div className="prediction-row" key={item.category}>
              <span>{item.category}</span>
              <div className="score-track">
                <div style={{ width: `${Math.min(percent, 100)}%` }} />
              </div>
              <strong>{percent}%</strong>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function SkillsCard({ skills }) {
  const groups = useMemo(
    () =>
      Object.entries(SKILL_GROUP_LABELS)
        .map(([key, label]) => ({ key, label, values: skills[key] || [] }))
        .filter((group) => group.values.length > 0),
    [skills]
  );

  return (
    <section className="card skills-card">
      <div className="card-title">
        <Sparkles size={20} />
        <h2>Extracted Skills</h2>
      </div>
      {groups.length === 0 ? (
        <p className="muted">No skills were extracted.</p>
      ) : (
        groups.map((group) => (
          <div className="skill-group" key={group.key}>
            <h3>{group.label}</h3>
            <div className="chips">
              {group.values.map((skill) => (
                <span className="chip" key={`${group.key}-${skill}`}>
                  {skill}
                </span>
              ))}
            </div>
          </div>
        ))
      )}
    </section>
  );
}

function JobRecommendations({ result, includeJobs }) {
  const jobs = result.recommended_jobs || [];

  if (!includeJobs) {
    return null;
  }

  return (
    <section className="jobs-section">
      <div className="section-heading">
        <BriefcaseBusiness size={22} />
        <div>
          <h2>Job Recommendations</h2>
          {result.job_search_query && <p>{result.job_search_query}</p>}
        </div>
      </div>

      {result.job_api_error && (
        <div className="notice warning">
          <AlertCircle size={19} />
          {result.job_api_error}
        </div>
      )}

      {jobs.length === 0 ? (
        <div className="empty-state">No job recommendations found.</div>
      ) : (
        <div className="jobs-list">
          {jobs.map((job, index) => (
            <JobCard job={job} key={`${job.title}-${job.company}-${index}`} />
          ))}
        </div>
      )}
    </section>
  );
}

function JobCard({ job }) {
  return (
    <article className="job-card">
      <div className="job-head">
        <div>
          <h3>{job.title || "Untitled Role"}</h3>
          <p>
            {[job.company, job.location].filter(Boolean).join(" • ") ||
              "Company details unavailable"}
          </p>
        </div>
        <span className="match-pill">{job.match_percentage || 0}% Match</span>
      </div>

      <p className="job-summary">{job.summary}</p>

      <SkillLine label="Matched" values={job.matched_skills || []} positive />
      <SkillLine label="Missing" values={job.possible_missing_skills || []} />

      {job.apply_link && (
        <a href={job.apply_link} className="apply-button" target="_blank" rel="noreferrer">
          Apply Now
        </a>
      )}
    </article>
  );
}

function SkillLine({ label, values, positive }) {
  if (!values.length) {
    return null;
  }

  return (
    <div className="skill-line">
      <span>{label}</span>
      <div className="chips compact">
        {values.map((value) => (
          <span className={`chip ${positive ? "success" : "outline"}`} key={value}>
            {value}
          </span>
        ))}
      </div>
    </div>
  );
}

function InfoRow({ label, value, strong }) {
  return (
    <div className="info-row">
      <span>{label}</span>
      <strong className={strong ? "accent-text" : ""}>{value || "N/A"}</strong>
    </div>
  );
}

export default App;
