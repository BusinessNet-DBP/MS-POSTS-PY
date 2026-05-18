from sqlalchemy import Column, Integer, String, Text, Boolean, ForeignKey, TIMESTAMP
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.database import Base


class Usuario(Base):
    __tablename__ = "usuarios"
    id                  = Column(Integer, primary_key=True)
    tipo_cuenta         = Column(String(20))
    email               = Column(String(100))
    password_hash       = Column(Text)
    foto_perfil         = Column(String(255))
    activo              = Column(Boolean, default=True)
    nombre_completo     = Column(String(150))
    biografia           = Column(Text)
    ubicacion           = Column(String(150))
    nombre_negocio      = Column(String(150))
    tipo_negocio        = Column(String(50))
    descripcion_negocio = Column(Text)

    publicaciones  = relationship("Publicacion",    back_populates="usuario")
    comentarios    = relationship("Comentario",     back_populates="usuario")
    respuestas     = relationship("Respuesta",      back_populates="usuario")
    likes          = relationship("Like",           back_populates="usuario")
    likes_com      = relationship("LikeComentario", back_populates="usuario")
    siguiendo      = relationship("Seguidor", foreign_keys="Seguidor.seguidor_id", back_populates="seguidor")
    seguidores     = relationship("Seguidor", foreign_keys="Seguidor.seguido_id",  back_populates="seguido")

    @property
    def nombre_display(self):
        if self.tipo_cuenta == "empresa":
            return self.nombre_negocio or self.email
        return self.nombre_completo or self.email


class Publicacion(Base):
    __tablename__ = "publicaciones"
    id             = Column(Integer, primary_key=True, index=True)
    usuario_id     = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    contenido      = Column(Text, nullable=False)
    imagen_url     = Column(Text, nullable=True)
    video_url      = Column(Text, nullable=True)
    categoria      = Column(String(50), default="general")
    vistas         = Column(Integer, default=0)
    fecha_creacion = Column(TIMESTAMP, server_default=func.now())
    deleted_at     = Column(TIMESTAMP, nullable=True)

    usuario     = relationship("Usuario",    back_populates="publicaciones")
    comentarios = relationship("Comentario", back_populates="publicacion",
                               order_by="Comentario.fecha_creacion")
    likes       = relationship("Like",       back_populates="publicacion")


class Comentario(Base):
    __tablename__ = "comentarios"
    id             = Column(Integer, primary_key=True, index=True)
    usuario_id     = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    publicacion_id = Column(Integer, ForeignKey("publicaciones.id"), nullable=False)
    contenido      = Column(Text, nullable=False)
    fecha_creacion = Column(TIMESTAMP, server_default=func.now())
    deleted_at     = Column(TIMESTAMP, nullable=True)

    usuario     = relationship("Usuario",    back_populates="comentarios")
    publicacion = relationship("Publicacion", back_populates="comentarios")
    respuestas  = relationship("Respuesta",  back_populates="comentario",
                               order_by="Respuesta.fecha_creacion")
    likes       = relationship("LikeComentario", back_populates="comentario")


class Respuesta(Base):
    __tablename__ = "respuestas"
    id             = Column(Integer, primary_key=True, index=True)
    usuario_id     = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    comentario_id  = Column(Integer, ForeignKey("comentarios.id"), nullable=False)
    contenido      = Column(Text, nullable=False)
    fecha_creacion = Column(TIMESTAMP, server_default=func.now())
    deleted_at     = Column(TIMESTAMP, nullable=True)

    usuario    = relationship("Usuario",    back_populates="respuestas")
    comentario = relationship("Comentario", back_populates="respuestas")


class LikeComentario(Base):
    __tablename__ = "likes_comentarios"
    id            = Column(Integer, primary_key=True, index=True)
    usuario_id    = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    comentario_id = Column(Integer, ForeignKey("comentarios.id"), nullable=False)
    activo        = Column(Boolean, default=True)
    fecha         = Column(TIMESTAMP, server_default=func.now())

    usuario    = relationship("Usuario",    back_populates="likes_com")
    comentario = relationship("Comentario", back_populates="likes")


class Like(Base):
    __tablename__ = "likes"
    id             = Column(Integer, primary_key=True, index=True)
    usuario_id     = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    publicacion_id = Column(Integer, ForeignKey("publicaciones.id"), nullable=False)
    activo         = Column(Boolean, default=True)
    fecha          = Column(TIMESTAMP, server_default=func.now())

    usuario     = relationship("Usuario",    back_populates="likes")
    publicacion = relationship("Publicacion", back_populates="likes")


class Seguidor(Base):
    __tablename__ = "seguidores"
    id          = Column(Integer, primary_key=True, index=True)
    seguidor_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    seguido_id  = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    fecha       = Column(TIMESTAMP, server_default=func.now())

    seguidor = relationship("Usuario", foreign_keys=[seguidor_id], back_populates="siguiendo")
    seguido  = relationship("Usuario", foreign_keys=[seguido_id],  back_populates="seguidores")