from django.shortcuts import render


def chatbot_page_view(request):
    """Page HTML du chatbot IA."""
    return render(request, 'gestion/chatbot.html')
def etudiant_page_view(request):
    """Page HTML module étudiant."""
    return render(request, 'gestion/etudiant.html')
