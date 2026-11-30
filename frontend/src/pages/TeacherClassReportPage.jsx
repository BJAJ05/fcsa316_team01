import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { formErrors } from '../api/formErrors.js'
import { useAuth } from '../auth/AuthContext.js'
import './TeacherClassReportPage.css'

function formatPercent(value) {
  return value === null ? '—' : `${value}%`
}

function ScoreDistribution({ bands }) {
  const data = bands.map(({ min_percent, max_percent, count }) => ({
    label: `${min_percent}–${max_percent}%`,
    count,
  }))

  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={data} title="Онооны тархалт" margin={{ top: 8, right: 8, left: 0, bottom: 4 }}>
        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="label" tick={{ fill: 'var(--muted)' }} />
        <YAxis allowDecimals={false} width={40} tick={{ fill: 'var(--muted)' }} />
        <Tooltip
          contentStyle={{ background: 'var(--bg)', color: 'var(--text)' }}
          itemStyle={{ color: 'var(--text)' }}
        />
        <Bar dataKey="count" name="Илгээлтийн тоо" fill="var(--accent)" />
      </BarChart>
    </ResponsiveContainer>
  )
}

// The questions most often answered wrong (up to 5), highest share of wrong answers first.
function HardestQuestions({ questions }) {
  if (questions.length === 0) {
    return <p className="muted">Алдсан асуулт алга.</p>
  }

  return (
    <ol className="status-list hardest-questions">
      {questions.map((question) => (
        <li className="status" key={question.question_id}>
          <strong>{question.text}</strong>
          <div className="list-row">
            <span className="muted">{question.assignment_title}</span>
            <span>
              {question.wrong_count} / {question.answer_count} буруу ({question.wrong_percent}%)
            </span>
          </div>
        </li>
      ))}
    </ol>
  )
}

function ReportTable({ rows, labelKey, heading, emptyMessage }) {
  if (rows.length === 0) {
    return <p className="muted">{emptyMessage}</p>
  }

  return (
    <div className="report-table-scroll" role="region" aria-label={heading} tabIndex={0}>
      <table className="table" aria-label={heading}>
        <thead>
          <tr>
            <th scope="col">{labelKey === 'email' ? 'Сурагчийн имэйл' : 'Даалгавар'}</th>
            <th scope="col">Илгээсэн</th>
            <th scope="col">Илгээгээгүй</th>
            <th scope="col">Гүйцэтгэл</th>
            <th scope="col">Дундаж оноо</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <th scope="row">{row[labelKey]}</th>
              <td>{row.submitted_count}</td>
              <td>{row.missing_count}</td>
              <td>{formatPercent(row.completion_percent)}</td>
              <td>{formatPercent(row.average_percent)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ClassReport({ report }) {
  return (
    <>
      <p>{report.class_name} · {report.subject}</p>
      <section>
        <h2>Ангийн гүйцэтгэл</h2>
        <p>
          {report.student_count} сурагч · {report.assignment_count} даалгавар
        </p>
        <dl className="report-summary">
          <div>
            <dt>Илгээсэн</dt>
            <dd>{report.submitted_count} / {report.expected_count}</dd>
          </div>
          <div>
            <dt>Илгээгээгүй</dt>
            <dd>{report.missing_count}</dd>
          </div>
          <div>
            <dt>Гүйцэтгэл</dt>
            <dd>{formatPercent(report.completion_percent)}</dd>
          </div>
          <div>
            <dt>Дундаж оноо</dt>
            <dd>{formatPercent(report.average_percent)}</dd>
          </div>
        </dl>
        <p className="hint">
          Гүйцэтгэлийг одоо элссэн сурагчид болон ангийн бүх даалгавраар тооцсон.
          Илгээсэн ажил бүрийн оноог хувиар илэрхийлж дундажласан.
        </p>
      </section>

      <section>
        <h2>Онооны тархалт</h2>
        {report.submitted_count > 0 ? (
          <ScoreDistribution bands={report.score_distribution} />
        ) : (
          <p className="muted">Одоогоор илгээсэн даалгавар алга.</p>
        )}
      </section>

      <section>
        <h2>Хамгийн олон алдсан асуултууд</h2>
        {report.submitted_count > 0 ? (
          <HardestQuestions questions={report.hardest_questions} />
        ) : (
          <p className="muted">Одоогоор илгээсэн даалгавар алга.</p>
        )}
      </section>

      <section>
        <h2>Даалгавар бүрийн гүйцэтгэл</h2>
        <ReportTable
          rows={report.assignments}
          labelKey="title"
          heading="Даалгавар бүрийн гүйцэтгэл"
          emptyMessage="Энэ ангид одоогоор даалгавар алга."
        />
      </section>

      <section>
        <h2>Сурагч бүрийн гүйцэтгэл</h2>
        <ReportTable
          rows={report.students}
          labelKey="email"
          heading="Сурагч бүрийн гүйцэтгэл"
          emptyMessage="Одоогоор элссэн сурагч алга."
        />
      </section>
    </>
  )
}

export default function TeacherClassReportPage() {
  const { classId } = useParams()
  const { authFetch } = useAuth()
  const [result, setResult] = useState(null)
  const currentResult = result?.classId === classId ? result : null

  useEffect(() => {
    let ignore = false
    authFetch(`/analytics/classes/${classId}/report/`)
      .then((report) => {
        if (!ignore) setResult({ classId, report })
      })
      .catch((error) => {
        if (!ignore) setResult({ classId, error: formErrors(error).general })
      })
    return () => {
      ignore = true
    }
  }, [authFetch, classId])

  return (
    <section className="class-report">
      <p><Link to={`/teacher/classes/${classId}`}>← Анги руу буцах</Link></p>
      <h1>Дүн ба тайлан</h1>
      {!currentResult ? (
        <p className="muted" role="status">Тайланг ачаалж байна…</p>
      ) : currentResult.report ? (
        <ClassReport report={currentResult.report} />
      ) : (
        <p className="alert" role="alert">{currentResult.error}</p>
      )}
    </section>
  )
}
