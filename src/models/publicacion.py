from sqlalchemy import Column, Integer, String, Text, Boolean, ForeignKey, TIMESTAMP
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.database import Base


class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True)
    email = Column(String(100))
    nombre_completo = Column(String(150))
    nombre_negocio = Column(String(150))
    foto_perfil = Column(Text, nullable=True)
    activo = Column(Boolean, default=True)

    publicaciones = relationship("Publicacion", back_populates="usuario")
    comentarios   = relationship("Comentario",  back_populates="usuario")   # ← CORREGIDO
    likes         = relationship("Like",        back_populates="usuario")


class Publicacion(Base):
    __tablename__ = "publicaciones"

    id          = Column(Integer, primary_key=True, index=True)
    usuario_id  = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    contenido   = Column(Text, nullable=False)
    imagen_url  = Column(Text, nullable=True)
    video_url   = Column(Text, nullable=True)
    fecha_creacion = Column(TIMESTAMP, server_default=func.now())
    deleted_at  = Column(TIMESTAMP, nullable=True)

    usuario    = relationship("Usuario",    back_populates="publicaciones")
    comentarios = relationship("Comentario", back_populates="publicacion", order_by="Comentario.fecha_creacion")
    likes      = relationship("Like",       back_populates="publicacion")


class Comentario(Base):
    __tablename__ = "comentarios"

    id             = Column(Integer, primary_key=True, index=True)
    usuario_id     = Column(Integer, ForeignKey("usuarios.id"),     nullable=False)
    publicacion_id = Column(Integer, ForeignKey("publicaciones.id"), nullable=False)
    contenido      = Column(Text, nullable=False)
    fecha_creacion = Column(TIMESTAMP, server_default=func.now())
    deleted_at     = Column(TIMESTAMP, nullable=True)

    usuario    = relationship("Usuario",    back_populates="comentarios")
    publicacion = relationship("Publicacion", back_populates="comentarios")


class Like(Base):
    __tablename__ = "likes"

    id             = Column(Integer, primary_key=True, index=True)
    usuario_id     = Column(Integer, ForeignKey("usuarios.id"),     nullable=False)
    publicacion_id = Column(Integer, ForeignKey("publicaciones.id"), nullable=False)
    activo         = Column(Boolean, default=True)
    fecha          = Column(TIMESTAMP, server_default=func.now())

    usuario    = relationship("Usuario",    back_populates="likes")
    publicacion = relationship("Publicacion", back_populates="likes")