# from django.contrib.auth.models import User
# from rest_framework.decorators import api_view,authentication_classes, permission_classes
# from rest_framework.authentication import TokenAuthentication
# from rest_framework.permissions import IsAuthenticated
# from rest_framework.response import Response
# from rest_framework import status
# from rest_framework.authtoken.models import Token
# from django.db.models import F
# from django.db.models import Q
# from microservices.authentication.models import Organization,Additional_User_information
# from microservices.form.models import Form,Form_Steps,Form_Field,Field,Form_Step_Field
# from microservices.campaign.models import Campaign
# from microservices.application.models import Application_Form
# from microservices.submit_application.models import Application_Step
# from admissionSystem.utils.decorators import jwt_authentication_required
# # Create your views here.
# @api_view(['GET'])
# @jwt_authentication_required
# def getForms(request):
#     if(request.method == 'GET'):
#         user = request.user
#         user_id = request.user_id
#         user_additional_information = Additional_User_information.objects.filter(user_id=user_id).first()
#         organization_id = user_additional_information.organization_id
#         forms = Form.objects.filter(organization_id=organization_id)
#         context = {
#             'forms': forms.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
# #Add Form
# @api_view(['POST'])
# @jwt_authentication_required
# def addForm(request):
#     if request.method == 'POST':
#         user = request.user
#         user_id = request.user_id
#         user_additional_information = Additional_User_information.objects.filter(user_id=user_id).first()
#         organization_id = user_additional_information.organization_id
#         name = request.data.get('name')
#         description = request.data.get('description')
#         step_names = request.data.get('step_names')
        
#         organization = Organization.objects.filter(id=organization_id).first()
        
#         form = Form.objects.create(name=name, description=description, organization=organization)
        
#         for step_name in step_names:
#             Form_Steps.objects.create(form=form, step_name=step_name)
        
#         context = {
#             'success': 'Form and steps added successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# # get steps by from id
# @api_view(['GET'])
# @jwt_authentication_required
# def getStepsById(request, form_id):
#     if request.method == 'GET':
#         steps = Form_Steps.objects.filter(form=form_id)  
#         step_data = []
        
#         for step in steps:
#             step_data.append({
#                 'id': step.id,
#                 'form_id': step.form.id,
#                 'step_name': step.step_name,
#             })
        
#         context = {
#             'steps': step_data
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# # update from  
# @api_view(['POST'])
# @jwt_authentication_required
# def updateForm(request):
#     if request.method == 'POST':
#         form_id = request.data.get('id')
#         name = request.data.get('name')
#         description = request.data.get('description')
#         step_names = request.data.get('step_names')
        
#         form = Form.objects.filter(id=form_id).first()
        
#         if form:
#             form.name = name
#             form.description = description
#             form.save()
            
#             Form_Steps.objects.filter(form=form).delete()
            
#             for step_name in step_names:
#                 Form_Steps.objects.create(form=form, step_name=step_name)
            
#             context = {
#                 'success': 'Form and steps updated successfully'
#             }
#             return Response(context)
#         else:
#             return Response(status=status.HTTP_404_NOT_FOUND)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['GET'])
# @jwt_authentication_required
# def deleteForm(request,form_id):
#     if(request.method == 'GET'):
#         form = Form.objects.filter(id=form_id).first()
#         form.delete()
#         context = {
#             'success': 'Form deleted successfully'
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# #get forms by id
# @api_view(['GET'])
# @jwt_authentication_required
# def getFormById(request, form_id):
#     if request.method == 'GET':
#         try:
#             form = Form.objects.get(id=form_id)
#         except Form.DoesNotExist:
#             return Response(status=status.HTTP_404_NOT_FOUND)

#         steps = Form_Steps.objects.filter(form=form)
        
#         step_data = []
        
#         for step in steps:
#             step_data.append({
#                 'id': step.id,
#                 'form_id': step.form.id,
#                 'step_name': step.step_name,
#             })
        
#         context = {
#             'form_id': form_id,
#             'steps_data': step_data
#         }
        
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['POST'])
# @jwt_authentication_required
# def copyForm(request):
#     if request.method == 'POST':
#         form_id = request.data.get('form_id')
        
#         form = Form.objects.filter(id=form_id).first()
        
#         if form:
#             name = "Copy of " + form.name
#             description = form.description
#             steps = Form_Steps.objects.filter(form=form)
            
#             new_form = Form.objects.create(name=name, description=description, organization=form.organization)
#             new_form.save()
            
#             for step in steps:
#                form_step = Form_Steps.objects.create(form=new_form, step_name=step.step_name)
#                form_step.save()
#                step_fields = Form_Step_Field.objects.filter(form=form, form_step=step)
#                for step_field in step_fields:
#                    form_step_field = Form_Step_Field.objects.create(form=new_form, form_step=form_step, name=step_field.name, mandatory=step_field.mandatory)
#                    form_step_field.save()
#             context = {
#                 'success': 'Form and steps copied successfully'
#             }
#             return Response(context)
#         else:
#             return Response(status=status.HTTP_404_NOT_FOUND)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
    
# @api_view(['POST'])
# def assignFieldsToForm(request):
#     if request.method == 'POST':
#         form_id = request.data.get('form_id')
#         fields_data = request.data.get('fields', [])
#         form = Form.objects.filter(id=form_id).first()
        
#         if form:
#             # Delete existing form-field associations
#             Form_Field.objects.filter(form=form).delete()

#             # Create new form-field associations
#             for field_data in fields_data:
#                 field_id = field_data.get('field_id')
#                 is_required = field_data.get('is_required', False)
                
#                 field = Field.objects.filter(id=field_id).first()
#                 if field:
#                     form_field = Form_Field.objects.create(
#                         form=form, 
#                         field=field,
#                         is_required=is_required  # Assuming Form_Field has an is_required attribute
#                     )
#                     form_field.save()

#             context = {
#                 'success': 'Fields assigned successfully'
#             }
#             return Response(context)
        
#         else:
#             context = {
#                 'error': 'Form not found'
#             }
#             return Response(context, status=status.HTTP_404_NOT_FOUND)
    
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# def getFieldsInForm(request,form_id):
#     if(request.method == 'GET'):
#         form_fields = Form_Field.objects.filter(form=form_id)
#         context = {
#             'form_fields': form_fields.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
# @api_view(['GET'])
# @jwt_authentication_required
# def getStepbyId(request,step_id):
#     if(request.method == 'GET'):
#         step = Form_Steps.objects.filter(id=step_id)
#         context = {
#             'step': step.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)
# @api_view(['POST'])
# @jwt_authentication_required
# def addFieldsInStep(request, form_id, step_id):
#     if request.method == 'POST':
#         form = Form.objects.filter(id=form_id).first()
#         step = Form_Steps.objects.filter(id=step_id).first()

#         # You should check if the form and step exist before proceeding further.

#         if not form or not step:
#             return Response({"error": "Form or Step not found."}, status=status.HTTP_400_BAD_REQUEST)

#         step_field = Form_Step_Field.objects.filter(form=form, form_step=step)
        
#         # Delete existing fields
#         if step_field:
#             step_field.delete()
        
#         fields = request.data.get('fields')
#         for field in fields:
#                 step_field = Form_Step_Field.objects.create(form=form, form_step=step, name=field['name'],mandatory=field['mandatory'] )
#                 step_field.save()
        
#         context = {
#             'success': 'Fields added successfully'
#         }
#         return Response(context)

#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @jwt_authentication_required
# def getFieldsByStep(request,step_id):
#     if(request.method == 'GET'):
#         step_fields = Form_Step_Field.objects.filter(form_step=step_id)
#         context = {
#             'step_fields': step_fields.values()
#         }
#         return Response(context)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

# @api_view(['GET'])
# @jwt_authentication_required
# def getFieldsByForm(request,form_id):
#     if(request.method == 'GET'):
#         form_fields = Form_Step_Field.objects.filter(form=form_id)
#         context = {
#             'form_fields': form_fields.values()
#         }
#         return Response(context)
    

# @api_view(['GET'])
# @jwt_authentication_required
# def getStepsByApplication(request, application_id):
#     if request.method == 'GET':
#         # Fetch the application form by ID
#         application = Application_Form.objects.filter(id=application_id).first()
#         if not application:
#             return Response({"error": "Application form not found."}, status=status.HTTP_400_BAD_REQUEST)
        
#         # Get the related campaign and form steps
#         campaign = application.campaign
#         steps = Form_Steps.objects.filter(form=campaign.form)
        
#         # Get the application step data for submission status
#         application_steps = Application_Step.objects.filter(application=application)
#         application_step_map = {step.step: step for step in application_steps}

#         # Prepare response data
#         response_data = []
#         for step in steps:
#             step_data = {
#                 'id': step.id,
#                 'step_name': step.step_name,  # Any other details you want from the step
#                 'is_submitted': 1 if step.id in application_step_map else 0  # Check if the step is submitted
#             }
#             response_data.append(step_data)

#         return Response({'steps': response_data}, status=status.HTTP_200_OK)
#     else:
#         return Response(status=status.HTTP_400_BAD_REQUEST)

        
       

