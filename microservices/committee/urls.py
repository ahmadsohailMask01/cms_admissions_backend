from django.urls import path
from . import views

urlpatterns = [
    path('get_committees', views.get_committees, name='get_committees'),
    path('get_committee/<int:id>', views.get_committee, name='get_committee'),
    path('add_committee', views.add_committee, name='add_committee'),
    path('update_committee/<int:id>', views.update_committee, name='update_committee'),
    path('delete_committee/<int:id>', views.delete_committee, name='delete_committee'),
]
