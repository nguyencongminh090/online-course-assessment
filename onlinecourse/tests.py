from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Choice, Course, Enrollment, Lesson, Question, Submission


class AssessmentTests(TestCase):
    fixtures = ['mock_exam']

    @classmethod
    def setUpTestData(cls):
        cls.course = Course.objects.get(name='Introduction to Django')
        cls.learner = get_user_model().objects.create_user('learner')
        Enrollment.objects.create(user=cls.learner, course=cls.course)
        cls.other_learner = get_user_model().objects.create_user('other-learner')
        Enrollment.objects.create(user=cls.other_learner, course=cls.course)
        cls.correct_choices = list(Choice.objects.filter(is_correct=True).values_list('pk', flat=True))
        cls.submit_url = reverse('onlinecourse:submit', args=[cls.course.pk])

    def setUp(self):
        self.client.force_login(self.learner)

    def test_all_correct_answers_pass_and_are_saved(self):
        response = self.client.post(self.submit_url, {'choice': self.correct_choices}, follow=True)
        submission = Submission.objects.get()
        self.assertRedirects(
            response,
            reverse('onlinecourse:show_exam_result', args=[self.course.pk, submission.pk]),
        )
        self.assertCountEqual(submission.choices.values_list('pk', flat=True), self.correct_choices)
        self.assertEqual(response.context['points'], 10)
        self.assertEqual(response.context['grade'], 100)
        self.assertContains(response, 'Congratulations')

    def test_missing_one_correct_option_loses_that_questions_points(self):
        option = Choice.objects.get(choice_text='ManyToManyField')
        choices = [choice for choice in self.correct_choices if choice != option.pk]
        response = self.client.post(self.submit_url, {'choice': choices}, follow=True)
        self.assertEqual(response.context['points'], 7)
        self.assertContains(response, 'You did not pass')

    def test_blank_attempt_scores_zero(self):
        response = self.client.post(self.submit_url, follow=True)
        self.assertEqual(response.context['grade'], 0)
        self.assertEqual(Submission.objects.get().choices.count(), 0)

    def test_rejects_malformed_and_out_of_course_choices_without_creating_attempt(self):
        other_course = Course.objects.create(name='Another course')
        lesson = Lesson.objects.create(course=other_course)
        question = Question.objects.create(lesson=lesson, question_text='Another question')
        other_choice = Choice.objects.create(question=question, choice_text='Another answer')
        for choice in ('invalid', other_choice.pk):
            with self.subTest(choice=choice):
                response = self.client.post(self.submit_url, {'choice': [choice]})
                self.assertEqual(response.status_code, 400)
        self.assertFalse(Submission.objects.exists())

    def test_submission_requires_a_post_and_an_enrollment(self):
        self.assertEqual(self.client.get(self.submit_url).status_code, 405)
        Enrollment.objects.filter(user=self.learner).delete()
        self.assertEqual(self.client.post(self.submit_url).status_code, 400)
        self.assertFalse(Submission.objects.exists())

    def test_other_learner_cannot_view_result(self):
        response = self.client.post(self.submit_url, {'choice': self.correct_choices})
        self.client.force_login(self.other_learner)
        self.assertEqual(self.client.get(response.url).status_code, 404)
