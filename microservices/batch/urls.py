from django.urls import path
from . import views

urlpatterns = [
    path('get_batches', views.getBatches),
    path('create_batch', views.createBatch),
    path('update_batch', views.updateBatch),
    path('delete_batch/<int:batch_id>', views.deleteBatch),
    path('get_batches_public', views.getBatchesPublic),
]
