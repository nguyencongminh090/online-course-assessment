import logging

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import generic
from django.views.decorators.http import require_POST

from .models import Course, Enrollment, Question, Submission

logger = logging.getLogger(__name__)


def registration_request(request):
    context = {}
    if request.method == 'GET':
        return render(request, 'onlinecourse/user_registration_bootstrap.html', context)
    elif request.method == 'POST':
        # Check if user exists
        username = request.POST['username']
        password = request.POST['psw']
        first_name = request.POST['firstname']
        last_name = request.POST['lastname']
        user_exist = False
        try:
            User.objects.get(username=username)
            user_exist = True
        except:
            logger.error("New user")
        if not user_exist:
            user = User.objects.create_user(username=username, first_name=first_name, last_name=last_name,
                                            password=password)
            login(request, user)
            return redirect("onlinecourse:index")
        else:
            context['message'] = "User already exists."
            return render(request, 'onlinecourse/user_registration_bootstrap.html', context)


def login_request(request):
    context = {}
    if request.method == "POST":
        username = request.POST['username']
        password = request.POST['psw']
        user = authenticate(username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('onlinecourse:index')
        else:
            context['message'] = "Invalid username or password."
            return render(request, 'onlinecourse/user_login_bootstrap.html', context)
    else:
        return render(request, 'onlinecourse/user_login_bootstrap.html', context)


def logout_request(request):
    logout(request)
    return redirect('onlinecourse:index')


def check_if_enrolled(user, course):
    is_enrolled = False
    if user.id is not None:
        # Check if user enrolled
        num_results = Enrollment.objects.filter(user=user, course=course).count()
        if num_results > 0:
            is_enrolled = True
    return is_enrolled


# CourseListView
class CourseListView(generic.ListView):
    template_name = 'onlinecourse/course_list_bootstrap.html'
    context_object_name = 'course_list'

    def get_queryset(self):
        user = self.request.user
        courses = Course.objects.order_by('-total_enrollment')[:10]
        for course in courses:
            if user.is_authenticated:
                course.is_enrolled = check_if_enrolled(user, course)
        return courses


class CourseDetailView(generic.DetailView):
    model = Course
    template_name = 'onlinecourse/course_details_bootstrap.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        course = self.object
        context['is_enrolled'] = check_if_enrolled(self.request.user, course)
        if context['is_enrolled']:
            context['questions'] = exam_questions(course.pk)
        return context


def enroll(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    user = request.user

    is_enrolled = check_if_enrolled(user, course)
    if not is_enrolled and user.is_authenticated:
        # Create an enrollment
        Enrollment.objects.create(user=user, course=course, mode='honor')
        course.total_enrollment += 1
        course.save()

    return HttpResponseRedirect(reverse(viewname='onlinecourse:course_details', args=(course.id,)))


def exam_questions(course_id):
    return (
        Question.objects.filter(lesson__course_id=course_id)
        .order_by('lesson__order', 'lesson_id', 'pk')
        .prefetch_related('choice_set')
    )


@login_required(login_url='onlinecourse:login')
@require_POST
def submit(request, course_id):
    enrollment = Enrollment.objects.filter(
        user=request.user, course_id=course_id,
    ).order_by('pk').first()
    if enrollment is None:
        return HttpResponseBadRequest('Enroll in this course before taking the exam.')

    questions = list(exam_questions(course_id))
    if not questions:
        return HttpResponseBadRequest('This course has no exam questions.')

    try:
        choice_ids = {int(value) for value in request.POST.getlist('choice')}
    except ValueError:
        return HttpResponseBadRequest('Invalid exam choice.')

    allowed_ids = {choice.pk for question in questions for choice in question.choice_set.all()}
    if not choice_ids <= allowed_ids:
        return HttpResponseBadRequest('Invalid exam choice.')

    with transaction.atomic():
        submission = Submission.objects.create(enrollment=enrollment)
        submission.choices.set(choice_ids)

    return redirect('onlinecourse:show_exam_result', course_id=course_id, submission_id=submission.pk)


@login_required(login_url='onlinecourse:login')
def show_exam_result(request, course_id, submission_id):
    submission = get_object_or_404(
        Submission.objects.select_related('enrollment__course'),
        pk=submission_id,
        enrollment__course_id=course_id,
        enrollment__user=request.user,
    )
    selected_ids = set(submission.choices.values_list('id', flat=True))
    points = 0
    total_points = 0
    results = []

    for question in exam_questions(course_id):
        choices = list(question.choice_set.all())
        correct_ids = {choice.pk for choice in choices if choice.is_correct}
        selected_for_question = {choice.pk for choice in choices} & selected_ids
        is_correct = bool(correct_ids) and selected_for_question == correct_ids
        earned = question.grade if is_correct else 0
        points += earned
        total_points += question.grade
        results.append({
            'question': question,
            'choices': [{'choice': choice, 'selected': choice.pk in selected_ids} for choice in choices],
            'correct': is_correct,
            'earned': earned,
        })

    grade = 100 * points / total_points if total_points else 0
    return render(request, 'onlinecourse/exam_result_bootstrap.html', {
        'course': submission.enrollment.course,
        'grade': grade,
        'passed': grade > 80,
        'points': points,
        'total_points': total_points,
        'results': results,
    })
