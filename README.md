# Online Course Assessment

This Django application extends the [IBM Skills Network starter project](https://github.com/ibm-developer-skills-network/tfjzl-final-cloud-app-with-database) with an assessment for enrolled learners. Staff can add questions to lessons and manage answer choices in Django Admin.

## Run locally

Prerequisites are Python 3.13 and an internet connection for installing dependencies and loading Bootstrap.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata mock_exam
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/admin/` and sign in as the superuser to manage courses, lessons, questions, choices, and submissions.

Open `http://127.0.0.1:8000/onlinecourse/` and register or sign in. Enroll in **Introduction to Django**, select answers in the mock exam, and submit. For the example exam, select **python manage.py migrate**, both **ForeignKey** and **ManyToManyField**, and **An HTTP response**.

A question earns its full point value when the learner selects every correct choice and no incorrect choices. The passing score is greater than 80%, as in the starter template.

## Verify

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

See the [submission checklist](submission/README.md) for the five file links and two screenshots.
