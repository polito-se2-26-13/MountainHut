from typing import Optional
from fastapi import BackgroundTasks
from server.config.config import FRONTEND_URL
from server.models.DAO.user import UserDAO
from server.models.DTO.user_dto import ChangePasswordEmail, EmailUserDTO, ResponseResetPassword, SetPasswordDTO, UserCreateDTO, UserResponseDTO, UserLoginDTO, UserLoginResponse, UserSearchResponse
from server.repositories.user_repository import UserRepository
from server.service.email_service import send_reset_password_to_user_email
from server.service.mapper_service import userdao_to_responsedto, login_response, userdao_to_userdto,userdao_to_userdto_detail,userDAO_to_searchResponse
from server.service.auth_service import generate_token
from server.utils.security import hash_password, verify_password
from server.models.error.conflict_error import ConflictError
from server.models.error.unauthorized_error import UnauthorizedError
from server.models.enum.user_type import UserType
from server.service.auth_service import generate_token_forgot_password
from server.service.email_service import information_email

class UserController():
    def __init__(self):
          self.repo= UserRepository()

    async def create_user(self,user:UserCreateDTO) -> UserResponseDTO:
     """Create a hiker - throws ConflictError if the email exists"""
     # only hikers register themselves, the staff accounts are the sample ones for now
     user.role=UserType.HIKER
     # one account per email, whatever capitals it is written with
     user.email=user.email.lower()
     users= await self.repo.get_user_by_email(user.email)
     if users:
      raise ConflictError("An account with this email already exists.")
     created= await self.repo.create_user(user,passHash=hash_password(user.password))
     return userdao_to_responsedto(created)

    async def login_user(self, userLog:UserLoginDTO)->UserLoginDTO:
      """Login user - throws 401 if email or password are wrong"""
      users= await self.repo.get_user_by_email(userLog.username)
      if users is None:
         raise UnauthorizedError("Wrong email or password.")
      userDto=userdao_to_userdto(users)
      if(verify_password(userLog.password,userDto.password)):
         if users.first_login:
            # a 204 cannot carry the token, so it is a normal answer that asks for the password change
            return login_response(generate_token_forgot_password(userDto.email),userdao_to_userdto_detail(users),True)
         else:
            # entering with the real password cancels a recovery asked by someone else
            if users.must_change_password:
               await self.repo.set_must_be_change(users.id,False)
            return login_response(generate_token(userDto),userdao_to_userdto_detail(users))
      else:
         raise UnauthorizedError("Wrong email or password.")

    async def find_user(self,name:Optional[str]=None,mail:Optional[str]=None,phone:Optional[str]=None)->list[UserSearchResponse]:
      # no hiker found is an empty list, the search itself went well
      list=await self.repo.get_user_by_field_hiker(name,mail,phone)
      resp=[]
      for l in list:
         resp.append(userDAO_to_searchResponse(l))
      return resp
   
    async def get_user(self, user_id:int)->UserDAO|None:
      return await self.repo.get_user(user_id)

    async def delete_user(self, user_id:int)->bool:
      return await self.repo.delete_user(user_id)
   
    async def reset_password(self,email:EmailUserDTO,bgt:BackgroundTasks|None):
      user:UserDAO=await self.repo.get_user_by_email(email.email)
      if user:
         try:
            jwt= generate_token_forgot_password(user.email)
            await self.repo.set_must_be_change(user.id,True)
            content=ChangePasswordEmail(
               email=user.email,
               link=f"{FRONTEND_URL}/set-password?token={jwt}"
            )
            information_email(send_reset_password_to_user_email,content,bgt)
         except Exception as e:
            await self.repo.set_must_be_change(user.id,False)
            raise(e)
         
      return ResponseResetPassword()
   
    async def set_password(self,ch_pw:SetPasswordDTO,email:str)->ResponseResetPassword:
      user:UserDAO= await self.repo.get_user_by_email(ch_pw.email)
      
      if user is None:
         raise UnauthorizedError("error during authentication")
      
      if user.email!=email:
         raise UnauthorizedError("error during authentication")

      if not (user.first_login or user.must_change_password):
         raise UnauthorizedError("error during authentication")
      
      await self.repo.set_password(user.id,hash_password(ch_pw.password))
      return ResponseResetPassword(msg="password change!")