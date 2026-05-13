from django.shortcuts import render


def chatbot_page_view(request):
    """Page HTML du chatbot IA."""
    return render(request, 'gestion/chatbot.html')
