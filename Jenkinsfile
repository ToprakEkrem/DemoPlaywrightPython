// Jenkins declarative pipeline with the same stages as azure-pipelines.yml.
pipeline {
    agent { docker { image 'mcr.microsoft.com/playwright/python:v1.49.0-noble' } }
    triggers { cron('H 1 * * *') }  // nightly regression
    options { timestamps() }

    stages {
        stage('Setup') {
            steps {
                sh 'rm -rf reports && mkdir reports'  // drop the committed snapshot: only this run's results count
                sh 'pip install -r requirements.txt'
                sh 'python -m playwright install chromium'  // match the installed Playwright version
                sh 'cd frontend && npm ci && npm run build'
            }
        }
        stage('Static analysis') {
            steps {
                sh 'ruff check . && ruff format --check .'
                sh 'bandit -c pyproject.toml -r backend tools -ll'
                sh 'pip-audit -r requirements.txt --strict'
                sh 'cd frontend && npm audit --audit-level=high'
            }
        }
        stage('Tests') {
            parallel {
                stage('API') {
                    steps { sh 'TRACE_SUITE=api pytest -m api --junitxml=reports/junit-api.xml' }
                }
                stage('UI') {
                    steps {
                        sh 'TRACE_SUITE=ui pytest -m ui --junitxml=reports/junit-ui.xml --tracing retain-on-failure --output reports/playwright'
                    }
                }
            }
        }
        stage('Performance') {
            steps { sh 'TRACE_SUITE=perf pytest -m perf -s --junitxml=reports/junit-perf.xml' }
        }
        stage('Traceability gate') {
            steps {
                sh 'pytest --collect-only -q -m "" > /dev/null'
                sh 'python tools/traceability.py --require-executed'
            }
        }
    }
    post {
        always {
            junit 'reports/junit-*.xml'
            archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true
        }
    }
}
